#!/usr/bin/env python3
"""Generate reproducible FICTIONAL enterprise records; never priority ground truth."""
import csv
import json
import sys
from datetime import date, timedelta
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from engine import analyze


def generate():
    records = []
    settings = ['during online classes', 'during office work', 'while editing documents', 'during a video call', 'while browsing', 'during a coding session', 'in a quiet study room', 'during a presentation']
    def add(product, brand, text, group, offset, rating, attachments=None):
        n = len(records) + 1
        records.append({'id': f'FIC-{n:04d}', 'text': text,
            'product_id': product, 'product_name': {'NOVA-14': 'NovaBook 14', 'ORBIT-15': 'Orbit Pro 15', 'NOVA-A65': 'Nova 65W Adapter'}[product],
            'brand': brand, 'source': ['review', 'support_ticket', 'service_feedback'][n % 3],
            'created_at': (date(2026, 9, 1) + timedelta(days=offset)).isoformat(),
            'customer_id': f'fictional-customer-{n:04d}', 'rating': rating,
            'attachments': attachments or [], 'data_provenance': 'deterministic fictional demonstration', 'scenario_group': group})
    # A growing cluster of laptop battery complaints with ordinary operating context.
    for i in range(48):
        duration = 55 + 3 * i
        text = f'The battery drains after {duration} minutes {settings[i % 8]}. Device batch N{1 + i // 8}.'
        offset = i % 20 if i < 12 else 21 + (i % 19)
        add('NOVA-14', 'Aster Devices (fictional)', text, 'battery complaint', offset, 2)
    for i in range(26):
        add('NOVA-14', 'Aster Devices (fictional)', f'There is a small scratch on the casing near position {i + 1}. The performance is excellent {settings[i % 8]}.', 'cosmetic complaint', i % 40, 4)
    for i in range(12):
        add('NOVA-14', 'Aster Devices (fictional)', f'The delivery was delayed by {i + 1} days for order zone {i + 1}. The screen is beautiful.', 'delivery complaint', (i * 3) % 40, 3)
    for i in range(18):
        add('NOVA-14', 'Aster Devices (fictional)', f'The battery is excellent {settings[i % 8]}; the display is bright on unit from batch G{i + 1}.', 'positive feedback', (i * 2) % 40, 5)
    for i in range(10):
        add('NOVA-14', 'Aster Devices (fictional)', f'The keyboard is unresponsive in row {i + 1}, but the screen works well {settings[i % 8]}.', 'mixed aspect feedback', 20 + i, 2)
    for i in range(24):
        add('ORBIT-15', 'Meridian Computing (fictional)', f'The laptop freezes after {i + 8} minutes {settings[i % 8]}. The keyboard is comfortable.', 'performance complaint', i % 40, 2)
    for i in range(14):
        add('ORBIT-15', 'Meridian Computing (fictional)', f'The WiFi disconnects {i + 1} times {settings[i % 8]}.', 'connectivity complaint', 20 + i, 2)
    for i in range(10):
        add('ORBIT-15', 'Meridian Computing (fictional)', f'The screen is bright and the performance is smooth for my {i + 1} daily sessions.', 'positive feedback', i * 4, 5)
    for i in range(8):
        add('NOVA-A65', 'Aster Devices (fictional)', f'The charger works well at desk {i + 1} {settings[i % 8]}.', 'adapter positive feedback', i * 5, 5)
    add('NOVA-A65', 'Aster Devices (fictional)', 'The charger sparked and smoke came from the power adapter while it was plugged in. Please investigate.', 'rare safety signal', 39, 1,
        [{'name': 'customer_photo_reference.jpg', 'kind': 'image', 'note': 'Fictional metadata only; no image file or computer-vision inference'}])
    add('NOVA-14', 'Aster Devices (fictional)', 'There is no battery swelling and the battery works well after replacement.', 'negation check', 39, 5)
    # Intentional re-imports test conservative duplicate suppression.
    for original in records[:8]:
        copied = dict(original)
        copied['id'] = f"COPY-{original['id']}"
        copied['source'] = 'support_ticket'
        copied['scenario_group'] = 'copied duplicate'
        records.append(copied)
    return records


def main():
    folder = ROOT / 'data/demo'
    folder.mkdir(parents=True, exist_ok=True)
    records = generate()
    (folder / 'enterprise_feedback.json').write_text(json.dumps(records, indent=2), encoding='utf-8')
    (folder / 'enterprise_feedback.jsonl').write_text('\n'.join(json.dumps(r) for r in records) + '\n', encoding='utf-8')
    columns = ['id','text','product_id','product_name','brand','source','created_at','customer_id','rating','data_provenance']
    with (folder / 'enterprise_feedback.csv').open('w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=columns, extrasaction='ignore')
        writer.writeheader()
        writer.writerows(records)
    result = analyze(records)
    (ROOT / 'artifacts/demo_analysis.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    (folder / 'PROVENANCE.json').write_text(json.dumps({
        'title': 'Fictional enterprise laptop feedback for functional demonstration',
        'generation': 'Deterministic Python templates, scripts/generate_demo.py, no personal or enterprise customer data',
        'rows': len(records), 'unique_rows_expected': len(records)-8, 'intentional_duplicate_rows': 8,
        'date_range': '2026-09-01 to 2026-10-10', 'brands_and_products': 'All fictional',
        'purpose': 'Demonstrate import, repeated-issue aggregation, mixed-aspect sentiment, negation, duplicate removal, rare safety escalation and transparent ranking.',
        'prohibited_claim': 'These scenarios are not independently annotated priority ground truth and do not establish model accuracy or enterprise business impact.',
        'attachment_note': 'A single illustrative attachment reference is metadata only; there is no associated image.'
    }, indent=2), encoding='utf-8')
    print(json.dumps({'rows':len(records), 'summary':result['summary'], 'top_issues':[{k:i[k] for k in ['id','priority_score','tier','complaint_count']} for i in result['issues'][:5]]}, indent=2))

if __name__ == '__main__': main()
