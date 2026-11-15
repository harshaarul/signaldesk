"""Render the project user manual as a self-contained printable HTML file."""
from pathlib import Path
import html
import re

ROOT = Path(__file__).resolve().parents[1]


def inline(value):
    value = html.escape(value)
    value = re.sub(r'`([^`]+)`', r'<code>\1</code>', value)
    return re.sub(r'\*\*([^*]+)\*\*', r'<strong>\1</strong>', value)


def main():
    lines = (ROOT / 'USER_MANUAL.md').read_text().splitlines()
    output = []
    index = 0
    while index < len(lines):
        line = lines[index]
        if not line.strip():
            index += 1
            continue
        if line.startswith('```'):
            block = []
            index += 1
            while index < len(lines) and not lines[index].startswith('```'):
                block.append(lines[index])
                index += 1
            output.append('<pre><code>' + html.escape('\n'.join(block)) + '</code></pre>')
        elif line.startswith('#'):
            level = len(line) - len(line.lstrip('#'))
            output.append(f'<h{level}>' + inline(line[level:].strip()) + f'</h{level}>')
        elif line.startswith('|'):
            rows = []
            while index < len(lines) and lines[index].startswith('|'):
                cells = lines[index].strip('|').split('|')
                if not all(re.fullmatch(r'\s*[-:]+\s*', c) for c in cells):
                    tag = 'th' if not rows else 'td'
                    rows.append('<tr>' + ''.join(f'<{tag}>' + inline(c.strip()) + f'</{tag}>' for c in cells) + '</tr>')
                index += 1
            output.append('<div class="table-scroll"><table>' + ''.join(rows) + '</table></div>')
            continue
        elif re.match(r'^\d+\. ', line):
            items = []
            while index < len(lines) and re.match(r'^\d+\. ', lines[index]):
                items.append('<li>' + inline(re.sub(r'^\d+\. ', '', lines[index])) + '</li>')
                index += 1
            output.append('<ol>' + ''.join(items) + '</ol>')
            continue
        else:
            output.append('<p>' + inline(line) + '</p>')
        index += 1
    style = '''body{margin:0;background:#eef1f6;color:#243041;font:17px/1.65 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}main{max-width:940px;margin:40px auto;padding:48px 60px;background:white;border:1px solid #dce1ea;border-radius:16px}h1{font-size:36px;line-height:1.2;color:#18253b}h2{font-size:25px;margin-top:40px;color:#253f88}p,li{max-width:85ch}li{margin:8px 0}code{font:0.88em/1.6 ui-monospace,monospace;background:#f0f3f8;padding:2px 5px;border-radius:4px;overflow-wrap:anywhere}pre{padding:18px;background:#17243a;color:#eff4ff;overflow:auto;border-radius:8px;white-space:pre-wrap;word-break:break-word}pre code{padding:0;background:none}table{width:100%;border-collapse:collapse;font-size:15px}th,td{border:1px solid #dae1ec;padding:12px;text-align:left;vertical-align:top}th{background:#edf1fa}.table-scroll{overflow:auto}.print{padding:10px 16px;border:0;border-radius:7px;background:#3554c5;color:white;font:inherit;cursor:pointer}@media(max-width:700px){main{margin:0;padding:25px 20px;border:0;border-radius:0}h1{font-size:30px}}@media print{body{background:white;font-size:11pt}main{max-width:none;border:0;padding:0;margin:0}.print{display:none}h2{break-after:avoid}tr,pre{break-inside:avoid}pre{color:#18253b;background:#f0f3f8}}'''
    page = '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>SignalDesk — User manual</title><style>' + style + '</style></head><body><main><button class="print" onclick="window.print()">Print / Save as PDF</button>' + '\n'.join(output) + '</main></body></html>'
    (ROOT / 'USER_MANUAL.html').write_text(page)
    print('USER_MANUAL.html generated')


if __name__ == '__main__':
    main()
