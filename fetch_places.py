"""Download only Overture Places parquet partitions intersecting Japan."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import io
from pathlib import Path
import re
import time
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

import pyarrow.parquet as pq

BASE = 'https://overturemaps-us-west-2.s3.us-west-2.amazonaws.com/'


def read_range(url, start, end, size):
    for attempt in range(3):
        try:
            req = Request(url, headers={'Range':f'bytes={start}-{end}'})
            with urlopen(req,timeout=90) as res:
                if res.headers.get('Content-Range') != f'bytes {start}-{end}/{size}':
                    raise OSError('unexpected range')
                data = res.read()
                if len(data)!=end-start+1:
                    raise OSError('incomplete range')
                return data
        except OSError:
            if attempt==2:
                raise
            time.sleep(2**attempt)


def intersects(url,size):
    trailer = read_range(url,max(0,size-262144),size-1,size)
    length = int.from_bytes(trailer[-8:-4],'little')+8
    if length>len(trailer):
        trailer = read_range(url,size-length,size-1,size)
    meta = pq.read_metadata(io.BytesIO(trailer))
    cols = {meta.schema.column(i).path:i for i in range(meta.num_columns)}
    for j in range(meta.num_row_groups):
        group = meta.row_group(j)
        x,y = [group.column(cols['bbox.'+k]).statistics for k in ('xmin','ymin')]
        if not x or not y or not x.has_min_max or not y.has_min_max:
            return True
        if x.max>=122 and x.min<=154 and y.max>=20 and y.min<=46:
            return True
    return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('release')
    parser.add_argument('dest',type=Path)
    opts=parser.parse_args()
    if not re.fullmatch(r'\d{4}-\d\d-\d\d\.\d+',opts.release):
        parser.error('Expected YYYY-MM-DD.N')
    prefix=f'release/{opts.release}/theme=places/type=place/'
    with urlopen(BASE+'?list-type=2&prefix='+prefix,timeout=60) as res:
        listing=ET.parse(res)
    if listing.findtext('{*}IsTruncated')!='false':
        raise ValueError('Incomplete index')
    parts=[(e.findtext('{*}Key'),int(e.findtext('{*}Size'))) for e in listing.findall('{*}Contents')
           if e.findtext('{*}Key').endswith('.parquet')]
    opts.dest.mkdir(parents=True,exist_ok=True)
    found=0
    with ThreadPoolExecutor(6) as pool:
        for (key,size),hit in zip(parts,pool.map(lambda p:intersects(BASE+p[0],p[1]),parts)):
            if not hit:
                continue
            found+=1
            target=opts.dest/Path(key).name
            print(key,size,flush=True)
            if target.exists() and target.stat().st_size==size:
                pq.read_metadata(target)
                continue
            tmp=target.with_suffix('.partial')
            step=8000000
            def chunk(start):
                return read_range(BASE+key,start,min(size,start+step)-1,size)
            with tmp.open('wb') as out:
                for block in pool.map(chunk,range(0,size,step)):
                    out.write(block)
            pq.read_metadata(tmp)
            tmp.replace(target)
    if not found:
        raise ValueError('No matching partitions')


if __name__=='__main__':
    main()
