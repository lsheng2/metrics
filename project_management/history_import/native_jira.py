"""Closed native Jira document reconstruction from owning-manifest bytes only."""

import base64
import re
from urllib.parse import urlsplit

from project_management.app.domain.history_import_values import (
    content_hash, decode_json, require, sha256_bytes, shape,
)


class JiraDocuments:
    def __init__(self, files, run, contract):
        self.files, self.run, self.contract = files, run, contract
        self.used, self.origins = set(), set()

    def document(self, path):
        require(path in self.files)
        self.used.add(path)
        value = decode_json(self.files[path])
        require(type(value) is dict)
        if value.get('storage_format') == 'jira-json-segments-v1':
            shape(value, 'storage_format logical_path byte_length chunk_bytes sha256 segments')
            require(value['logical_path'] == path)
            size, chunk = value['byte_length'], value['chunk_bytes']
            require(type(size) is int and 0 < size <= 256 * 1024**2)
            require(type(chunk) is int and 0 < chunk <= 8 * 1024**2)
            count = (size + chunk - 1) // chunk
            require(count <= 256)
            stem = path.rsplit('/', 1)[-1][:-5]
            expected = [f'runs/{self.run}/jira-evidence/segments/{stem}/{n}.json' for n in range(count)]
            require(value['segments'] == expected)
            parts = []
            for index, name in enumerate(expected):
                require(name in self.files)
                self.used.add(name)
                part = decode_json(self.files[name])
                shape(part, 'index data')
                require(type(part['index']) is int and part['index'] == index)
                require(type(part['data']) is str)
                raw = base64.b64decode(part['data'], validate=True)
                require(len(raw) == min(chunk, size - index * chunk))
                parts.append(raw)
            raw = b''.join(parts)
            require(len(raw) == size and sha256_bytes(raw) == value['sha256'])
            value = decode_json(raw)
            require(type(value) is dict)
        # Nested descriptors and response-payload variants have no admitted verifier.
        require(value.get('storage_format') is None)
        return value

    def response(self, number, meta):
        require(type(number) is int and number > 0)
        path = f'runs/{self.run}/jira-evidence/{number}.json'
        envelope = self.document(path)
        shape(envelope, 'schema_version workspace_id run_id rule_hash principal_id '
              'jira_instance_id origin response')
        require(envelope['schema_version'] == 1 and envelope['run_id'] == self.run)
        for key in ('workspace_id', 'rule_hash', 'principal_id'):
            require(envelope[key] == meta[key])
        require(envelope['jira_instance_id'] == self.contract['jira_instance_id'])
        record = envelope['response']
        shape(record, 'request_number path parameters payload sha256 binding origin validation')
        require(type(record['request_number']) is int and record['request_number'] == number)
        require(record['validation'] == 'json_object' and type(record['payload']) is dict)
        require(record['sha256'] == content_hash(record['payload']))
        require(record['origin'] == envelope['origin'])
        origin = urlsplit(envelope['origin'])
        require(origin.scheme == 'https' and bool(origin.hostname) and not origin.username
                and not origin.password and not origin.path and not origin.query and not origin.fragment)
        require(origin.port is None or 0 < origin.port <= 65535)
        self.origins.add(envelope['origin'])
        require(len(self.origins) == 1)
        binding = record['binding']
        shape(binding, 'workspace_id run_id rule_hash principal_id issue_id capture_id '
              'capture_sequence previous_capture_id')
        require(binding['run_id'] == self.run)
        require(all(binding[k] == meta[k] for k in binding if k != 'run_id'))
        route = record['path']
        require(type(record['parameters']) is dict)
        if route == f"/rest/api/2/issue/{meta['issue_id']}":
            require(set(record['parameters']) <= {'fields', 'expand'})
        else:
            require(route == f"/rest/api/2/issue/{meta['issue_id']}/comment")
            require(set(record['parameters']) <= {'startAt', 'maxResults', 'orderBy'})
        return record

    def snapshot(self, raw):
        value = decode_json(raw)
        require(type(value) is dict)
        if value.get('storage_format') is None:
            return value
        require(value['storage_format'] == 'jira-snapshot-refs-v1')
        shape(value, 'storage_format run_id source issue_response comments history_count '
              'attachment_count search_updated')
        require(value['run_id'] == self.run)
        meta = value['source']
        shape(meta, 'schema_version workspace_id rule_hash principal_id issue_id issue_key capture_id '
              'capture_sequence previous_capture_id fetched_at detail_updated consistent_read coverage source_hash')
        require(value['search_updated'] is None)
        require(all(type(value[k]) is int and value[k] == 0 for k in ('history_count', 'attachment_count')))
        detail = self.response(value['issue_response'], meta)
        require(detail['path'] == f"/rest/api/2/issue/{meta['issue_id']}")
        require(detail['parameters'].get('fields') == '*all')
        payload = detail['payload']
        require(payload['id'] == meta['issue_id'] and payload['key'] == meta['issue_key'])
        fields = payload['fields']
        require(type(fields) is dict and fields.get('updated') == meta['detail_updated'])
        require(type(value['comments']) is list and len(value['comments']) <= 100000)
        comments = []
        for pair in value['comments']:
            require(type(pair) is list and len(pair) == 2 and all(type(n) is int for n in pair))
            number, index = pair
            require(index >= 0)
            response = self.response(number, meta)
            require(response['path'] == f"/rest/api/2/issue/{meta['issue_id']}/comment")
            rows = response['payload']['comments']
            require(type(rows) is list and index < len(rows))
            row = rows[index]
            require(type(row) is dict and type(row['id']) is str and
                    re.fullmatch(r'[1-9][0-9]{0,63}', row['id']) is not None)
            require(all(type(row[k]) is str and bool(row[k]) for k in ('created', 'updated')))
            require(type(row['body']) in (str, dict, list))
            comments.append({
                **{k: row[k] for k in ('id', 'body', 'created', 'updated')},
                'author_id': principal(row.get('author')), 'update_author_id': principal(row.get('updateAuthor')),
                'visibility': row.get('visibility'), 'raw': row,
            })
        return {**meta, 'raw_fields': fields, 'comments': comments, 'field_history': [],
                'attachments': [], 'search_updated': None}

    def complete(self):
        require({p for p in self.files if p.startswith(f'runs/{self.run}/jira-evidence/')} == self.used)


def principal(value):
    if value is None:
        return None
    require(type(value) is dict)
    result = value.get('key') or value.get('accountId') or value.get('name')
    require(result is None or type(result) is str)
    return result
