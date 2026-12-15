import tempfile, unittest
from pathlib import Path
from PIL import Image
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import motion, motion_health

class MotionContractTests(unittest.TestCase):
    def test_graph_contract(self):
        graph={node:{'class_type':kind,'inputs':{field:''}} for node,kind,field in [('282','LoadImage','image'),('335','LoadImage','image'),('355','PrimitiveStringMultiline','value'),('330','SaveVideo','filename_prefix')]}
        motion.validate_entrance_workflow(graph)
        for malformed in ({}, {'282':None}, {**graph,'355':{'class_type':'Other','inputs':{'value':''}}}):
            with self.assertRaisesRegex(ValueError,'入场方案与适配器不匹配'):
                motion.validate_entrance_workflow(malformed)
    def test_frame_bytes_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); out=root/'out';out.mkdir()
            first=root/'input.png'; last=root/'input.jpg'
            Image.new('I;16',(4,4),512).save(first)
            Image.new('RGB',(4,4),'red').save(last,icc_profile=b'profile-fixture')
            names=motion.preserve_frame_inputs(out,[first,last])
            self.assertEqual(names,['first.png','last.jpg'])
            for source,name in zip([first,last],names):
                self.assertEqual(source.read_bytes(),(out/name).read_bytes())
    def test_explicit_service_independent_of_decoder(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); runtime=root/'custom-python.exe';runtime.touch();(root/'main.py').touch()
            self.assertEqual(motion_health.service_paths({'service_root':str(root),'service_python':str(runtime),'decoder':'elsewhere'}),(runtime,root))
            self.assertIsNone(motion_health.service_paths({'service_root':str(root)}))

if __name__ == '__main__':
    unittest.main()
