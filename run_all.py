"""Recreate analytics artifacts from the original extracted dataset."""
from pathlib import Path
import argparse, subprocess, sys, shutil
p=argparse.ArgumentParser()
p.add_argument("data",type=Path)
a=p.parse_args()
root=Path(__file__).resolve().parent
data=a.data.resolve()
out=root/"output"; out.mkdir(exist_ok=True)
subprocess.run([sys.executable,str(root/"clean.py"),str(data),"--output",str(out)],check=True)
subprocess.run([sys.executable,str(root/"analyze.py"),str(data),"--db",str(out/"zippto.sqlite")],check=True)
for x in ["answer_table.csv","audit.json"]: shutil.copy2(out/x,root/"artifacts"/x)
subprocess.run([sys.executable,str(root/"build_report.py")],check=True)
subprocess.run([sys.executable,"-m","unittest","discover","-s",str(root/"tests"),"-v"],cwd=root,check=True)
