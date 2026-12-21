"""Offline disposable-image acceptance; synthetic state only, no model requests.

Run inside the exact target image with public tools at /review-tools (read-only),
HERMES_HOME=/opt/data/home and tmpfs /opt/data and /tmp. This is NOT a live probe.
"""
import ast
import asyncio
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, '/review-tools')
from runtime_context import init_overlay, render
from runtime_context.capture_public_sources import FIXTURE_RECIPES


def main():
    source = Path('/opt/hermes')
    originals = {name: (source / name).read_bytes() for name in render.BASE_SHA256}
    version = render.reviewed_version(originals)
    # v1.0.5's overlay inputs are byte-identical to the v1.0.3 recipe, so
    # reviewed_version() reports the shared recipe identity. The immutable
    # image digest in the manifests is the release discriminator.
    assert version == 'v1.0.3', version
    expected = json.loads(os.environ["HERMES_REVIEW_EXPECTED"])
    with tempfile.TemporaryDirectory(prefix='runtime-review-') as directory:
        root = Path(directory)
        bundle, output, fixtures = root / 'bundle', root / 'overlay', root / 'fixtures'
        bundle.mkdir(); output.mkdir(); fixtures.mkdir()
        (bundle / 'expected.json').write_text(json.dumps(expected))
        actual = init_overlay.prepare(source, bundle, output)
        assert actual == expected
        assert init_overlay.prepare(source, bundle, output) == actual
        for name in FIXTURE_RECIPES[version]:
            if name == 'gateway/executor_context.py':
                text = (source / 'gateway/run.py').read_text()
                nodes = [n for n in ast.walk(ast.parse(text))
                         if isinstance(n, ast.AsyncFunctionDef) and n.name == '_run_in_executor_with_context']
                assert len(nodes) == 1
                segment = ast.get_source_segment(text, nodes[0])
                assert segment is not None
                data = (segment + '\n').encode()
            else:
                data = (source / name).read_bytes()
            assert hashlib.sha256(data).hexdigest() == FIXTURE_RECIPES[version][name], name
            target = fixtures / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        os.environ['HERMES_PUBLIC_SOURCE_FIXTURES'] = str(fixtures)
        import test_runtime_context
        import test_chat_approval_plugin
        suite = unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromModule(module)
                                   for module in (test_runtime_context, test_chat_approval_plugin))
        result = unittest.TextTestRunner(verbosity=1).run(suite)
        assert result.wasSuccessful(), 'image-extracted fixture/adapter tests failed'
        # Load the complete rendered modules against REAL target dependencies,
        # not the AST harness stubs (all patch.dict scopes have now unwound).
        for name in ('gateway/session_policy.py', 'hermes_cli/plugin_session.py',
                     'hermes_cli/plugins_context.py', 'gateway/plugin_command_choice.py',
                     'gateway/session_commands.py'):
            module_name = name[:-3].replace('/', '.')
            spec = importlib.util.spec_from_file_location(module_name, output / name)
            assert spec is not None and spec.loader is not None
            module = importlib.util.module_from_spec(spec)
            sys.modules[module_name] = module
            try:
                spec.loader.exec_module(module)
            except ModuleNotFoundError as exc:
                print(json.dumps({'init_and_regressions': 'PASS', 'tests': result.testsRun,
                                  'full_runtime_import': 'BLOCKED', 'missing_module': exc.name,
                                  'output_sha256': actual}, sort_keys=True))
                raise SystemExit(2)
        policy = sys.modules['gateway.session_policy']
        session = sys.modules['hermes_cli.plugin_session']
        async def exercise():
            for label, surface in (('cli', 'cli'), ('tui', 'tui'), ('gui', 'desktop'), ('tool', 'cli')):
                frozen = policy.LocalSessionPolicy(label, surface, '/opt/data', None, (), '{}',
                                                   json.dumps({'source': label}), '{}')
                with policy.active_policy_scope(frozen), policy.command_dispatch_scope():
                    assert session.session_surface() == surface
                    assert session.session_launch_source() == (None if label == 'tool' else label)
                    assert await asyncio.to_thread(session.command_is_live)
                    assert await asyncio.to_thread(session.claim_command_dispatch)
                    assert not await asyncio.to_thread(session.claim_command_dispatch)
                assert policy.active_policy() is None
                assert not session.command_is_live()
        asyncio.run(exercise())
        print(json.dumps({'disposable_image_probe': 'PASS', 'version': version,
                          'tests': result.testsRun, 'output_sha256': actual}, sort_keys=True))


if __name__ == '__main__':
    main()
