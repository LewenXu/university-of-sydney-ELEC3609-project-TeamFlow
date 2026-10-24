"""Stream complete audit records as spreadsheet-compatible CSV."""

import csv
import json
import re

from django.utils import timezone


HEADERS = ['Timestamp', 'Actor', 'Action', 'Entity', 'Entity ID', 'Details', 'IP address']


class CsvBuffer:
    def write(self, value):
        return value


def safe_cell(value):
    text = '' if value is None else str(value)
    if text.startswith(('\t', '\r', '\n')) or re.match(r'^[\s\ufeff]*[=+\-@]', text):
        return "'" + text
    return text


def audit_csv_rows(queryset):
    writer = csv.writer(CsvBuffer(), quoting=csv.QUOTE_ALL, lineterminator='\r\n')
    # UTF-8 BOM lets desktop spreadsheet apps detect Chinese/Unicode names.
    yield '\ufeff'
    yield writer.writerow(HEADERS)
    for event in queryset.iterator(chunk_size=1000):
        row = [
            timezone.localtime(event.created_at).isoformat(),
            event.actor.display_name if event.actor else 'System',
            event.action,
            event.entity_type,
            event.entity_id,
            json.dumps(event.details, ensure_ascii=False, separators=(',', ':')),
            event.ip_address or '',
        ]
        yield writer.writerow([safe_cell(value) for value in row])
