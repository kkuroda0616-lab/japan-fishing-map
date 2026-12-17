"""Build national review outputs in an isolated staging directory."""
from pathlib import Path
import argparse
import shutil
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pbf', type=Path)
    parser.add_argument('boundaries', type=Path)
    parser.add_argument('work', type=Path)
    parser.add_argument('places', nargs='+', type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    work = args.work.resolve()
    work.mkdir(parents=True, exist_ok=False)
    for pattern in ('*.py','index.html','survey-candidates.json','verified-spots.json','coastal-cells.zip'):
        for file in root.glob(pattern):
            shutil.copy(file, work)
    shutil.copytree(root/'licenses',work/'licenses')

    def run(script,*params):
        subprocess.run([sys.executable,'-B',script,*params],check=True,cwd=work)

    run('build_depth.py','--baseline')
    run('extract_japan.py',args.pbf.resolve(),'evidence')
    run('osm_shapes.py',args.pbf.resolve(),'evidence','ways')
    run('extract_places.py','places',*[path.resolve() for path in args.places])
    run('screen_japan.py','evidence','ways','places',args.boundaries.resolve(),
        'location-review.json','audit.json')
    run('batch_review.py','audit.json')
    run('build_depth.py')
    run('check_data.py')
    run('-m','unittest')


if __name__=='__main__':
    main()
