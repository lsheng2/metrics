from pathlib import Path
import runpy
import sys


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from ai_host.exit_inventory import install_exit_capture
install_exit_capture()
from ai_host.tests.qualification_entry import prepare_qualification_entry
prepare_qualification_entry(Path(__file__).resolve())
runner = runpy.run_path(str(ROOT / 'scripts/validation/run_report_authoring_tests.py'))
temporary_root, port = Path(sys.argv[1]), sys.argv[2]
runner['run_tests'].__globals__['ROOT'] = temporary_root


def invoke_serve(arguments):
    from django.core.management import execute_from_command_line
    sys.argv = ['manage.py', 'serve', '--host', '127.0.0.1', '--port', port]
    execute_from_command_line(sys.argv)
    return 0


runner['pytest'].main = invoke_serve
raise SystemExit(runner['run_tests']([]))
