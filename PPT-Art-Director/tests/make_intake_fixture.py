"""Nine-page intake coverage fixture; NOT the product's PPT production engine."""
from pathlib import Path
from pptx import Presentation
from pptx.util import Inches
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE

out=Path(__file__).resolve().parents[1]/'test-artifacts'
out.mkdir(exist_ok=True)
p=Presentation()
p.slide_width= Inches(12.8);p.slide_height= Inches(7.2)
pages=[('测试原稿：街区阅读空间','所有数据均为虚构的功能测试数据，不代表真实研究。'),
       ('01 空间与人','章节页：从使用关系出发'),
       ('阅读空间的三项需求','安静阅读\n小组讨论\n面向街区的公共活动'),
       ('图像展示','视觉素材独立于正文，图像来源应保留。'),
       ('虚构使用数据','上午 12 人、下午 24 人、晚间 18 人。'),
       ('两种空间组织方式','集中阅读区：管理集中\n分散阅读点：使用灵活'),
       ('信息密集页','\n'.join(f'约束 {i}：确保通行、阅读与维护的关系明确。' for i in range(1,10))),
       ('实施安排','先调查，再设计，再评估。每个阶段都有明确责任。'),
       ('结语','保留内容关系，自由设计视觉。')]
for title,body in pages:
    slide=p.slides.add_slide(p.slide_layouts[6])
    slide.shapes.add_textbox(Inches(.7), Inches(.5), Inches(11.4), Inches(.8)).text=title
    slide.shapes.add_textbox(Inches(.7), Inches(1.6), Inches(6), Inches(4.8)).text=body
    slide.notes_slide.notes_text_frame.text='测试备注：需要保留来源和限定条件。'
table=p.slides[5].shapes.add_table(3,2,Inches(7), Inches(2), Inches(5), Inches(2)).table
for row,values in zip(table.rows,[('方案','特点'),('集中','便于管理'),('分散','使用灵活')]):
    for cell,value in zip(row.cells,values):cell.text=value
chart=CategoryChartData();chart.categories=['上午','下午','晚间'];chart.add_series('虚构人数',[12,24,18])
p.slides[4].shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED,Inches(6.8), Inches(2), Inches(5.3), Inches(3.7),chart)
image=Path.home()/'Documents/ChatGPT/gpt挂件更新与维护/ppt-art-director-validation/art_from_pptx_20261026/images/bg_A.png'
if image.is_file():p.slides[3].shapes.add_picture(str(image),Inches(6.8), Inches(2),width=Inches(5.3))
p.save(out/'intake-nine-pages.pptx')
print(out/'intake-nine-pages.pptx')
