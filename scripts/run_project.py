"""Run tests and the complete cached GIS workflow with one command."""
import argparse,json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from src.config import load_config,resolve

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--config');parser.add_argument('--study-area',choices=['district','municipal']);parser.add_argument('--qgis-python',help='Optional QGIS Python executable; use a QGIS-enabled environment');args=parser.parse_args()
    cfg=load_config(args.config,args.study_area);options=[]
    if args.config:options+=['--config',str(Path(args.config).resolve())]
    if args.study_area:options+=['--study-area',args.study_area]
    # Complete software tests precede mutation of the generated output namespace.
    steps=[['-m','pytest','-q'],['scripts/prepare_data.py','--offline']+(['--config',str(Path(args.config).resolve())] if args.config else []),
        ['scripts/run_analysis.py','--mode','full']+options,['scripts/finalize_reports.py']+options,
        ['scripts/evaluate_available.py']+options,['scripts/render_route_details.py']+options,['scripts/benchmark_scales.py']+options,['scripts/analyze_sensitivity.py']+options,['scripts/verify_outputs.py']+options]
    for step in steps:
        print('RUN:',sys.executable,*step,flush=True)
        result=subprocess.run([sys.executable,*step],cwd=ROOT)
        if result.returncode:return result.returncode
    report=json.loads((resolve(cfg,'output')/'reports/run_report.json').read_text())
    if report['status']!='complete' or len(report['stages'])!=10:raise ValueError('Full workflow incomplete')
    if args.qgis_python:
        result=subprocess.run([args.qgis_python,'scripts/build_qgis_project.py','--output',str(resolve(cfg,'output'))],cwd=ROOT)
        if result.returncode:return result.returncode
    print('Complete. Run: python -m streamlit run dashboard/app.py',flush=True)
    return 0

if __name__=='__main__':raise SystemExit(main())
