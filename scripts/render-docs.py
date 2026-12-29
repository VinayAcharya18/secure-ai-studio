"""Build PDF postmortem and visual security assessment from repository documentation."""
from pathlib import Path
from xml.sax.saxutils import escape
import re
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle,getSampleStyleSheet
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle,PageBreak
from PIL import Image,ImageDraw,ImageFont
root=Path(__file__).resolve().parents[1];docs=root/"docs"
styles=getSampleStyleSheet()
styles.add(ParagraphStyle(name="DocTitle",fontName="Helvetica-Bold",fontSize=25,leading=29,textColor=colors.HexColor("#142842"),spaceAfter=12))
styles.add(ParagraphStyle(name="DocHead",fontName="Helvetica-Bold",fontSize=14,leading=18,textColor=colors.HexColor("#155e75"),spaceBefore=10,spaceAfter=7))
styles.add(ParagraphStyle(name="DocBody",fontName="Helvetica",fontSize=10,leading=14,textColor=colors.HexColor("#26364a"),spaceAfter=7))
styles.add(ParagraphStyle(name="Cell",fontName="Helvetica",fontSize=9,leading=12,textColor=colors.HexColor("#26364a")))
styles.add(ParagraphStyle(name="HeaderCell",fontName="Helvetica-Bold",fontSize=9,leading=12,textColor=colors.white))
def rich(s):
    s=escape(s.replace("–","-").replace("—","-").replace("’","'").replace("“",'"').replace("”",'"'))
    s=re.sub(r"\*\*(.*?)\*\*",r"<b>\1</b>",s)
    return s
def p(s,sty="DocBody"):return Paragraph(rich(s),styles[sty])
def footer(canvas,doc):
    w,h=A4;canvas.setFillColor(colors.HexColor("#155e75"));canvas.rect(0,h-11,w,11,fill=1,stroke=0)
    canvas.setStrokeColor(colors.HexColor("#d5dde6"));canvas.line(45,45,w-45,45)
    canvas.setFont("Helvetica",9);canvas.setFillColor(colors.HexColor("#607184"))
    canvas.drawString(45,30,"Assignment 1 / Fictional incident / Blameless review")
    canvas.drawRightString(w-45,30,f"Page {doc.page}")
md=(docs/"POSTMORTEM.md").read_text().splitlines();flow=[];i=0
while i<len(md):
    line=md[i].strip();i+=1
    if not line:continue
    if line.startswith("# "):flow.append(p(line[2:],"DocTitle"))
    elif line.startswith("## "):
        if line=="## Reconcile and refund affected users":flow.append(PageBreak())
        flow.append(p(line[3:],"DocHead"))
    elif line.startswith("|"):
        rows=[line]
        while i<len(md) and md[i].startswith("|"):rows.append(md[i]);i+=1
        cells=[[x.strip() for x in row.strip("|").split("|")] for row in rows if not re.match(r"^\|[\s:|-]+$",row)]
        data=[[p(x,"HeaderCell" if j==0 else "Cell") for x in row] for j,row in enumerate(cells)]
        widths=[75,430] if len(cells[0])==2 else [50,120,335]
        tbl=Table(data,colWidths=widths,repeatRows=1)
        tbl.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#155e75")),("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.HexColor("#f2f6fa"),colors.white]),("VALIGN",(0,0),(-1,-1),"TOP"),("TOPPADDING",(0,0),(-1,-1),8),("BOTTOMPADDING",(0,0),(-1,-1),8),("LINEBELOW",(0,0),(-1,0),1,colors.HexColor("#155e75"))]))
        flow.extend([tbl,Spacer(1,8)])
    else:flow.append(p(line))
SimpleDocTemplate(str(docs/"POSTMORTEM.pdf"),pagesize=A4,leftMargin=45,rightMargin=45,topMargin=46,bottomMargin=58,title="Blameless incident postmortem",author="Assignment 1 – AI-assisted candidate review").build(flow,onFirstPage=footer,onLaterPages=footer)
# Evidence-linked risk assessment: compact visual matrix for review
im=Image.new("RGB",(1500,1040),"#f5f7fb");d=ImageDraw.Draw(im)
def f(size,b=False):return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans"+("-Bold" if b else "")+".ttf",size)
def t(x,y,s,size=22,c="#1d324a",b=False):d.text((x,y),s,font=f(size,b),fill=c)
t(45,34,"SECURITY ASSESSMENT",38,b=True);t(45,90,"Fictional studio • threat, control, evidence and remaining verification",22,"#5b6f86")
cols=[45,220,555,970,1290];heads=["ASSET","THREAT / INITIAL RISK","CONTROL","EVIDENCE","STATUS"]
d.rounded_rectangle((34,143,1466,198),10,fill="#1d324a")
for x,h in zip(cols,heads):t(x,159,h,17,"#ffffff",True)
rows=[
("Job + manifest","Cross-user access","Owner check + private download","200 → 404","LOCAL PASS","high"),
("API listing","Bulk scraping","API throttle; Nginx configured","130 OK → 120 OK / 10 blocked","LOCAL PASS","high"),
("Credits","Double charge / lost credit","Atomic reserve/capture + idempotency","Concurrency & retry tests","LOCAL PASS","high"),
("Frontend","Broken localhost config","Same-origin path + synthetic probe","Alert fired in 1.02 s","LOCAL PASS","high"),
("PostgreSQL","Data isolation failure","Least privilege + forced RLS","Real PG 16.2 tests passed","LOCAL PASS","high"),
("CI / image","Leaked keys / vulnerabilities","Gitleaks + pip-audit + Trivy","Local scans pass; image pending","PARTIAL","medium"),
("Registration","Automated accounts","Single-use proof of work","Invalid/replay → 403","LOCAL PASS","medium"),
("Edge / ops","Abuse / missed alert","WAF-style rules + alert routing","API tested; Compose pending","PARTIAL","medium")]
for i,(asset,threat,control,evid,status,risk) in enumerate(rows):
    y=213+i*90
    d.rounded_rectangle((34,y,1466,y+78),8,fill="#ffffff",outline="#dbe3ed")
    d.rounded_rectangle((cols[0],y+12,cols[0]+104,y+40),5,fill="#fbd5d5" if risk=="high" else "#fff0cf")
    t(cols[0]+9,y+17,risk.upper(),15,"#a33a3a" if risk=="high" else "#946000",True)
    t(cols[0],y+46,asset,16,b=True);t(cols[1],y+26,threat,18);t(cols[2],y+26,control,17);t(cols[3],y+26,evid,16)
    color="#08734b" if status=="LOCAL PASS" else "#9a5900";t(cols[4],y+26,status,16,color,True)
t(45,957,"Source: actual local evaluation.json and unit-test log; pending controls are configuration only.",18,"#5b6f86")
t(45,985,"No production systems tested. PostgreSQL passed outside Docker; native edge and image scanning remain pending.",17,"#5b6f86")
im.save(docs/"risk-assessment.png")
