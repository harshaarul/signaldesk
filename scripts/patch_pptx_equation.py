"""Create native DrawingML Office Math in the score shape (PowerPoint 2010+).
Schema: Microsoft MS-ODRAWXML section 3.5 Math.
"""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from lxml import etree as E
from copy import deepcopy
ROOT=Path(__file__).resolve().parents[1]
src=ROOT/'artifacts/build/review2-draft.pptx';out=ROOT/'artifacts/build/review2-native-math.pptx'
ns={'a':'http://schemas.openxmlformats.org/drawingml/2006/main','p':'http://schemas.openxmlformats.org/presentationml/2006/main','m':'http://schemas.openxmlformats.org/officeDocument/2006/math','a14':'http://schemas.microsoft.com/office/drawing/2010/main'}
Q=lambda pref,key:'{'+ns[pref]+'}'+key
with ZipFile(src) as zin,ZipFile(out,'w',ZIP_DEFLATED) as zout:
 for info in zin.infolist():
  data=zin.read(info.filename)
  if info.filename=='ppt/slides/slide12.xml':
   tree=E.fromstring(data)
   match=tree.xpath('//p:sp[p:nvSpPr/p:cNvPr[@name="EditableEquation"]]',namespaces=ns)
   assert len(match)==1
   sp=match[0];pa=sp.find('p:txBody/a:p',ns)
   text=''.join(pa.xpath('.//a:t/text()',namespaces=ns))
   assert '0.30' in text
   for el in list(pa):
    if el.tag != Q('a','pPr'):pa.remove(el)
   mat=E.SubElement(pa,Q('a14','m'),nsmap={'a14':ns['a14'],'m':ns['m']})
   ompara=E.SubElement(mat,Q('m','oMathPara'));om=E.SubElement(ompara,Q('m','oMath'));r=E.SubElement(om,Q('m','r'))
   pr=E.SubElement(r,Q('a','rPr'),sz='2325',b='1');fill=E.SubElement(pr,Q('a','solidFill'));E.SubElement(fill,Q('a','srgbClr'),val='315BE8');E.SubElement(pr,Q('a','latin'),typeface='Arial')
   E.SubElement(r,Q('m','t')).text=text
   data=E.tostring(tree,xml_declaration=True,encoding='UTF-8',standalone=True)
  zout.writestr(info,data)
print(out)
