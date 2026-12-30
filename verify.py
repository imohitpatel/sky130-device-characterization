from pathlib import Path
import json, hashlib, re, unittest
import numpy as np

class Study(unittest.TestCase):
    def test_inputs(self):
        for name,digest in json.loads(Path("inputs.json").read_text()).items():
            self.assertEqual(hashlib.sha256(Path(name).read_bytes()).hexdigest(),digest,name)

    def test_calibration(self):
        d=np.loadtxt("audit/quadratic.csv",delimiter=",",skiprows=1)
        fit=d[:,1]==1
        np.testing.assert_equal(d[fit,0],[-20,40,100])
        self.assertEqual(sum(~fit),118)
        np.testing.assert_allclose(abs(d[~fit,2:5]).max(axis=0),[.02881,.03576,.047],atol=.0001)

    def test_transfer(self):
        d=np.loadtxt("corners/results.csv",delimiter=",",skiprows=1,dtype=str)
        self.assertEqual(list(d[:,0]),["tt","ss","ff"])
        for name,*fields in d:
            t,i=np.loadtxt("corners/"+name+"_thermal.dat").T
            np.testing.assert_equal(t,np.arange(-20,101))
            np.testing.assert_allclose(np.array(fields[:2],float),[-1e6*i[45],-100*np.ptp(i)/i[45]])
            self.assertTrue(np.all(np.array(fields,float)>0))
            a,y=np.loadtxt("corners/"+name+"_vtc.dat").T
            self.assertGreater(y[0],1.79)
            self.assertLess(y[-1],.01)
            self.assertLess(abs(np.interp(float(fields[2]),a,y)-float(fields[2])),.001)

    def test_timing(self):
        d=np.loadtxt("audit/slew.csv",delimiter=",",skiprows=1,dtype=str)
        np.testing.assert_equal(d[:,3].astype(int).reshape(4,4).min(axis=0),[18,15,10,2])
        self.assertLess(np.ptp(np.loadtxt("audit/step.csv",delimiter=",",skiprows=1)[:,1:],axis=0).max(),.002)

    def test_page(self):
        page=Path("index.html").read_text(encoding="utf8")+json.loads(Path("notes.js").read_text().split("=",1)[1].rstrip(";"))
        for name in re.findall(r'(?:href|src)="([^"]+)"',page):
            if name.startswith("#"): self.assertIn('id="'+name[1:]+'"',page)
            else: self.assertTrue(Path(name).is_file(),name)
        points=json.loads(Path("bias.js").read_text().split("=",1)[1].rstrip(";"))
        self.assertEqual(len(points),177)
        self.assertAlmostEqual(points[75][1],points[75][4],places=6)

if __name__=="__main__":
    unittest.main()
