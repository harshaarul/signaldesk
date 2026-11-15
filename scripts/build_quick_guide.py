"""Create the one-page plain-language SignalDesk handover guide."""
from pathlib import Path
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, KeepTogether

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'deliverables/SignalDesk_Quick_Guide.pdf'
styles=getSampleStyleSheet()
styles.add(ParagraphStyle(name='GuideTitle',fontName='Helvetica-Bold',fontSize=27,leading=31,textColor=colors.HexColor('#17243a'),spaceAfter=8))
styles.add(ParagraphStyle(name='GuideHeading',fontName='Helvetica-Bold',fontSize=12,leading=15,textColor=colors.HexColor('#3554c5'),spaceBefore=12,spaceAfter=4))
styles.add(ParagraphStyle(name='GuideBody',fontName='Helvetica',fontSize=10.5,leading=14,spaceAfter=5))
sections=[
('What is this?', 'SignalDesk helps you read customer feedback, find repeated product problems and decide what to investigate first. It shows the reviews behind each result and saves your investigation notes.'),
('What is inside the ZIP?', 'The complete ZIP contains the app, two ready-to-use prediction models, 100,500 historical reviews, setup and start commands, a detailed manual, and research results. It leaves out private uploads, passwords and your saved working database. Keep the extracted folder together.'),
('How do I open it?', '1. Extract SignalDesk_Complete.zip and open its SignalDesk folder.<br/>2. Double-click Open_SignalDesk.command.<br/>3. Keep the Terminal window open; your browser opens automatically.<br/>The launcher downloads missing Python and packages, checks the data and models, then starts the app. First setup needs internet. You do not need separate setup commands or administrator access. Stop with Control+C in Terminal.'),
('What should I try first?', 'Select Amazon Electronics, open Issue queue, choose an issue and read its supporting reviews. Save an owner, status and note. Use Export report to download a brand report or review table. Treat a flagged issue as something to check, rather than a confirmed product fault.'),
('What is on GitHub?', 'Open <link href="https://github.com/harshaarul/signaldesk" color="#3554c5">github.com/harshaarul/signaldesk</link> while signed in to an account with access. Start with README.md. Use Releases to download the complete ZIP. USER_MANUAL.html has detailed instructions; DEPLOYMENT.md explains online hosting. The app code is in app/ and engine/.'),
('Do I need to train anything?', 'No. The supplied models are ready. Repeating the same training did not improve the checked scores. Running the app applies those models to reviews; it does not train them. Improving predictions needs better examples and separate testing. The optional Train_Project.command creates separate experiments and does not replace the working models.'),
('Can I use it online?', 'The project includes a free-host setup with password access. It shows the existing review results and accepts up to 5,000 new rows. Online changes may reset after a restart, so download reports to keep them. Full-data reprocessing stays on the laptop. Use the online address only after deployment has been checked.'),
('Where is my work saved?', 'Your laptop saves work in data/signaldesk.sqlite3. Keep this file private. Stop the app before backing up the database and any companion files. For help with setup, imports or backups, open USER_MANUAL.html in the project folder.')]
story=[Paragraph('SignalDesk',styles['GuideTitle']),Paragraph('Your one-page getting-started guide',styles['GuideBody'])]
for heading,body in sections:story.append(KeepTogether([Paragraph(heading,styles['GuideHeading']),Paragraph(body,styles['GuideBody'])]))
def metadata(canvas,doc):
 canvas.setTitle('SignalDesk - Quick Guide');canvas.setAuthor('');canvas.setCreator('SignalDesk');canvas._doc.info.producer='SignalDesk'
SimpleDocTemplate(str(OUT),pagesize=A4,rightMargin=43,leftMargin=43,topMargin=32,bottomMargin=28).build(story,onFirstPage=metadata)
print(OUT)
