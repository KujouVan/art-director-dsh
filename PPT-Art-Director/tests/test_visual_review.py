import copy,hashlib,json,tempfile,unittest
from pathlib import Path
from PIL import Image
from scripts.visual_review import validate_review
class ReviewTests(unittest.TestCase):
    def test_evidence_bound_to_output_and_all_pages(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);output=root/'result.pptx';output.write_bytes(b'final')
            pages=[]
            for number in (1,2):
                image=root/f'{number}.png';Image.new('RGB',(16,9),(number,0,0)).save(image)
                pages.append(dict(page=number,render=image.name,render_sha256=hashlib.sha256(image.read_bytes()).hexdigest(),observation='主体与字区清晰',anchor_relation='保持蓝白对比，改变构图',semantic_review='信息完整',repairs=[],verdict='pass'))
            valid=dict(output_sha256=hashlib.sha256(output.read_bytes()).hexdigest(),deck_review='封面与正文主次清楚，正文保留足够阅读空间',unresolved=[],pages=pages)
            path=root/'review.json'
            def run(value):
                path.write_text(json.dumps(value),encoding='utf-8')
                return validate_review(root,output,2,path)
            self.assertEqual(run(valid),valid)
            invalid=[]
            for key,value in [('output_sha256','old'),('pages',pages[:1]),('unresolved',['正文过弱'])]:
                item=copy.deepcopy(valid);item[key]=value;invalid.append(item)
            item=copy.deepcopy(valid);item['pages'][1]['page']=1;invalid.append(item)
            item=copy.deepcopy(valid);item['pages'][0]['render']='../escape.png';invalid.append(item)
            item=copy.deepcopy(valid);item['pages'][0]['render_sha256']='old';invalid.append(item)
            item=copy.deepcopy(valid);item['pages'][0]['verdict']='fail';invalid.append(item)
            for item in invalid:
                with self.subTest(item=item),self.assertRaises(ValueError):run(item)
if __name__=='__main__':unittest.main()
