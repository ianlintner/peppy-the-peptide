"""Observatory validator and path-pinned vendor hash tests."""
import hashlib, json, shutil, struct, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import observatory_check as oc


def glb(extra=None) -> bytes:
    doc = dict({'asset': {'version': '2.0'}}, **(extra or {}))
    j = json.dumps(doc).encode()
    j += b' ' * (-len(j) % 4)
    return b'glTF' + struct.pack('<II', 2, 12 + 8 + len(j)) + struct.pack('<II', len(j), 0x4E4F534A) + j


class RealRepo(unittest.TestCase):
    def test_repo_passes(self):
        self.assertEqual(oc.check(ROOT / 'site', ROOT / 'content'), [])
        self.assertEqual(oc.verify_vendor(ROOT), [])

    def test_three_exemption_covers_only_pinned_files(self):
        ok, bad = oc.three_exempt(ROOT)
        self.assertEqual(bad, [])
        self.assertEqual({p.relative_to(ROOT / 'site/vendor').as_posix() for p in ok}, set(oc.THREE_FILES))


class Fixture(unittest.TestCase):
    """A throwaway copy of the pieces the validators read."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='obs-test-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.site, self.content = self.tmp / 'site', self.tmp / 'content'
        shutil.copytree(ROOT / 'site' / 'observatory', self.site / 'observatory')
        shutil.copytree(ROOT / 'content', self.content, ignore=shutil.ignore_patterns('games'))
        self.stops_path = self.content / 'observatory' / 'stops.json'

    def stops(self):
        return json.loads(self.stops_path.read_text())

    def save(self, doc):
        self.stops_path.write_text(json.dumps(doc))

    def mutate(self, fn):
        doc = self.stops()
        fn(doc['stops'])
        self.save(doc)

    def problems(self):
        return oc.check(self.site, self.content)

    def has(self, needle):
        found = [p for p in self.problems() if needle in p]
        self.assertTrue(found, f'expected a problem containing {needle!r}, got {self.problems()}')

    def test_baseline_clean(self):
        self.assertEqual(self.problems(), [])

    def test_bad_slug_and_duplicate(self):
        self.mutate(lambda s: s[1].update(slug=s[0]['slug']))
        self.has('slug must be unique')
        self.mutate(lambda s: s[1].update(slug='Bad Slug'))
        self.has('slug must be unique')

    def test_pdb_and_source_url(self):
        self.mutate(lambda s: s[0].update(pdb='1d0r'))
        self.has('pdb must be four upper-case')
        self.mutate(lambda s: s[0].update(pdb='1D0R', source={'title': 't', 'url': 'https://example.com/x'}))
        self.has('source.url')

    def test_unknown_lesson(self):
        self.mutate(lambda s: s[0].update(lesson='nope'))
        self.has('not an existing lesson slug')

    def test_poster_alt_length(self):
        self.mutate(lambda s: s[0].update(poster_alt='too short'))
        self.has('poster_alt needs at least 25')

    def test_camera_shape(self):
        self.mutate(lambda s: s[0]['camera'].update(position=[1, 2]))
        self.has('camera needs position and target')
        self.mutate(lambda s: s[0]['camera'].update(position=[1, 2, 3], target=[1, 2, 3]))
        self.has('position equals target')
        self.mutate(lambda s: s[0]['camera'].update(target=[0, 0, 0], near=5, far=1))
        self.has('near must be below far')

    def test_safety_lint(self):
        self.mutate(lambda s: s[0].update(text='Take 5 mg daily.'))
        self.has('dose-like quantity')
        self.mutate(lambda s: s[0].update(text='Like Ozempic.'))
        self.has('drug/brand name')

    def test_asset_limits(self):
        (self.site / 'observatory' / s0(self)['poster']).write_bytes(b'x' * (oc.POSTER_MAX + 1))
        self.has('over the 200000 limit')

    def test_missing_model(self):
        (self.site / 'observatory' / s0(self)['model']).unlink()
        self.has('does not exist')

    def test_glb_with_embedded_textures_rejected(self):
        (self.site / 'observatory' / s0(self)['model']).write_bytes(glb({'images': [{'uri': 'x.png'}]}))
        self.has('embedded images')

    def test_glb_total_budget(self):
        def grow(stops):  # five stops of 1.4 MB each: every file fits its own limit, the sum does not fit 6 MB
            for n in range(3, 5):
                stops.append(dict(stops[0], slug=f'extra-{n}', model=f'models/extra-{n}.glb'))
        self.mutate(grow)
        for stop in self.stops()['stops']:
            (self.site / 'observatory' / stop['model']).write_bytes(glb() + b'\0' * 1_400_000)
        self.has('GLBs total')
        self.assertEqual([p for p in self.problems() if 'over the 1500000' in p], [])

    def test_code_line_and_byte_budgets(self):
        (self.site / 'observatory' / 'tour.js').write_text('// x\n' * 401)
        self.has('401 lines')
        (self.site / 'observatory' / 'observatory.css').write_text('a{}' * 14000)
        self.has('budget')

    def test_main_may_not_import_three_statically(self):
        f = self.site / 'observatory' / 'main.js'
        f.write_text("import * as T from '../vendor/three/build/three.module.js';\n" + f.read_text())
        self.has('must not import three.js statically')

    def test_page_must_match_stops_json(self):
        page = self.site / 'observatory' / 'index.html'
        page.write_text(page.read_text().replace('data-fov="35"', 'data-fov="36"', 1))
        self.has('data-fov')
        page.write_text(page.read_text().replace('id="obs-reset"', 'id="x"'))
        self.has('lacks id="obs-reset"')

    def test_status_must_sit_outside_stage(self):
        page = self.site / 'observatory' / 'index.html'
        text = page.read_text()
        status = '<p id="obs-status" role="status" aria-live="polite"></p>'
        self.assertIn(status, text)
        page.write_text(text.replace(status, '').replace('</div></section>', status + '</div></section>'))
        self.has('#obs-status must come before')


def s0(case):
    return case.stops()['stops'][0]


ARCH_HEAD = ('| File | Package | Version | Source | License | SHA-256 (as committed) | Upstream SHA-256 (reference only) |\n'
             '|---|---|---|---|---|---|---|\n')


class VendorPins(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='vendor-test-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.patched = b"} from '../../../build/three.module.js';\n"
        self.upstream = b"} from 'three';\n"
        self.rel = 'site/vendor/three/examples/jsm/loaders/GLTFLoader.js'
        (self.tmp / self.rel).parent.mkdir(parents=True)
        (self.tmp / self.rel).write_bytes(self.patched)
        self.committed, self.up = self.h(self.patched), self.h(self.upstream)

    @staticmethod
    def h(b):
        return hashlib.sha256(b).hexdigest()

    def arch(self, committed=None, upstream=None):
        row = f"| `{self.rel}` | three | 0.187.0 | src | MIT | `{committed or self.committed}` | `{upstream or self.up}` |\n"
        (self.tmp / 'ARCHITECTURE.md').write_text('# x\n\n' + ARCH_HEAD + row + f'\nprose digest `{self.up}`\n')

    def verify(self):
        return oc.verify_vendor(self.tmp, required=(self.rel,))

    def test_committed_hash_passes(self):
        self.arch()
        self.assertEqual(self.verify(), [])

    def test_unpatched_upstream_substitution_fails(self):
        self.arch()
        (self.tmp / self.rel).write_bytes(self.upstream)
        problems = self.verify()
        self.assertEqual(len(problems), 1)
        self.assertIn('does not match the committed pin', problems[0])

    def test_upstream_digest_is_not_accepted_as_committed(self):
        self.arch(committed=self.up)  # a careless table edit that pins the upstream hash
        (self.tmp / self.rel).write_bytes(self.patched)
        self.assertEqual(len(self.verify()), 1)

    def test_digest_in_another_row_does_not_satisfy_a_path(self):
        self.arch()
        other = f"| `site/vendor/htm/htm.mjs` | htm | 3.1.1 | s | Apache-2.0 | `{self.h(b'other')}` | n/a |\n"
        text = (self.tmp / 'ARCHITECTURE.md').read_text() + other
        (self.tmp / 'ARCHITECTURE.md').write_text(text)
        (self.tmp / 'site/vendor/htm').mkdir(parents=True)
        (self.tmp / 'site/vendor/htm/htm.mjs').write_bytes(self.patched)  # matches GLTFLoader's pin, not its own
        self.assertEqual(len(oc.verify_vendor(self.tmp, required=('site/vendor/htm/htm.mjs',))), 1)

    def test_missing_row_fails(self):
        (self.tmp / 'ARCHITECTURE.md').write_text('# no table\n')
        self.assertIn('no committed SHA-256 row', self.verify()[0])

    def test_unpinned_file_in_three_folder_cannot_skip_url_scan(self):
        self.arch()
        (self.tmp / 'site/vendor/three/extra.js').write_text('fetch("https://evil.example/x")')
        ok, bad = oc.three_exempt(self.tmp)
        self.assertEqual({p.name for p in ok}, {'GLTFLoader.js'})
        self.assertEqual(len(bad), 1)
        self.assertIn('extra.js', bad[0])

    def test_modified_pinned_file_loses_exemption(self):
        self.arch()
        (self.tmp / self.rel).write_bytes(self.upstream)
        ok, bad = oc.three_exempt(self.tmp)
        self.assertEqual(ok, set())
        self.assertEqual(len(bad), 1)


if __name__ == '__main__':
    unittest.main()
