#!/usr/bin/env python3
# Parts of this file follow ask_models.py of evidence-verdicts-v1 (pull request 98 to ilblackdragon/deltaleague): the check
# of the endpoint, the opener that follows no redirect, the request, the answers kept under the sha256 of the prompt and
# the command line. Those parts are Copyright (c) 2026 the Priced In authors and used under the MIT licence; see NOTICE.md.
"""Ask a model on your own machine every item, as a solvability check. Standard library only.

    python ask_model.py --endpoint http://localhost:11434/v1 --model qwen3:8b --out solvers.json

It sends each prompt alone, at temperature 0, to an OpenAI-compatible chat endpoint and keeps the
answer it read (a letter, or a number) and whether it matches the gold answer. No generated text is
kept. It is a check, not a gate: `build_set.py` does not read its output, and an item a model misses
stays in the set. Use it to see whether a larger open model settles the items a small one misses.

The endpoint must be on this machine (localhost, 127.0.0.1 or ::1). The script refuses any other
host, sends no key, follows no redirect and uses no proxy, whatever the environment says, so a
prompt goes to the named port on this machine and nowhere else, and no paid service can be called
by accident. A run can be stopped and continued: answered prompts are skipped.
"""
import argparse
import hashlib
import http.client
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from decimal import Decimal, InvalidOperation
from pathlib import Path

HERE = Path(__file__).resolve().parent
ON_THIS_MACHINE = ('localhost', '127.0.0.1', '::1')


class StayHere(urllib.request.HTTPRedirectHandler):
    """A redirect is an answer from somewhere else: it is not followed."""

    def redirect_request(self, *args, **kwargs):
        return None


def local_opener():
    # An empty ProxyHandler switches off every proxy the environment or the system settings name.
    return urllib.request.build_opener(urllib.request.ProxyHandler({}), StayHere)


def check_endpoint(endpoint):
    if any(mark in endpoint for mark in ('@', '\\')) or endpoint != endpoint.strip() or ' ' in endpoint:
        raise ValueError(f'{endpoint!r} is not a plain address on this machine')
    address = urllib.parse.urlsplit(endpoint)
    if address.scheme not in ('http', 'https') or address.hostname not in ON_THIS_MACHINE:
        raise ValueError(f'{endpoint} is not on this machine; ask_model.py only talks to localhost')
    return endpoint.rstrip('/') + '/chat/completions'


def read_answer(text, scorer):
    """The answer in a reply: for a choice item the last boxed mark, or else a mark alone on the last line, where a
    digit is a mark that is never an answer; for the others the last boxed number, or else the last number. A thought
    before the answer is left out."""
    text = (text or '').rpartition('</think>')[2]
    if scorer == 'choice':
        marks = [piece[0] for piece in text.split('\\boxed{')[1:] if piece[:1] and piece[0] in 'ABCDE12345' and piece[1:2] == '}']
        if not marks:
            last = text.rstrip().rpartition('\n')[2].lstrip()
            marks = [last[0]] if last[:1] and last[0] in 'ABCDE12345' and last[1:] in ('', '.', ')') else []
        return marks[-1] if marks and marks[-1] in 'ABCDE' else None
    if '\\boxed{' in text:        # a box that holds anything beside a number is no answer, as for the platform's scorer
        found = re.findall(r'\\boxed\{\s*(-?\d+(?:\.\d+)?)\s*\}', text)
        return found[-1] if found else None
    found = re.findall(r'-?\d+(?:\.\d+)?', text)
    return found[-1] if found else None


def agrees(answer, item):
    if answer is None:
        return False
    if item['scorer'] == 'choice':
        return answer == item['answer']
    try:
        return Decimal(answer) == Decimal(str(item['answer']))
    except InvalidOperation:
        return False


def ask(url, model, prompt, max_tokens, timeout, opener):
    body = json.dumps({'model': model, 'messages': [{'role': 'user', 'content': prompt}], 'temperature': 0,
                       'max_tokens': max_tokens}).encode('utf-8')
    request = urllib.request.Request(url, data=body, headers={'Content-Type': 'application/json'})
    with opener.open(request, timeout=timeout) as response:
        content = json.loads(response.read())['choices'][0]['message'].get('content')
    if content is not None and not isinstance(content, str):
        raise ValueError('the reply holds no text')
    return content


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--endpoint', required=True, help='an OpenAI-compatible base URL on this machine, e.g. http://localhost:11434/v1')
    parser.add_argument('--model', required=True)
    parser.add_argument('--set', type=Path, default=HERE / 'health-records-v1.json')
    parser.add_argument('--out', type=Path, default=HERE / 'solvers.json')
    parser.add_argument('--max-tokens', type=int, default=2048)
    parser.add_argument('--timeout', type=float, default=300)
    parser.add_argument('--limit', type=int, help='at most this many items per family')
    args = parser.parse_args(argv)
    if sys.version_info < (3, 10):
        sys.exit('ask_model.py needs Python 3.10 or newer')
    try:
        url = check_endpoint(args.endpoint)
    except ValueError as exc:
        sys.exit(str(exc))
    opener = local_opener()
    items = json.loads(args.set.read_text(encoding='utf-8'))
    saved = json.loads(args.out.read_text(encoding='utf-8')) if args.out.exists() else {}
    answers = saved.setdefault(args.model, {})
    for family, rows in items.items():
        for item in rows[:args.limit] if args.limit else rows:
            key = hashlib.sha256(item['prompt'].encode('utf-8')).hexdigest()
            if key in answers:
                continue
            try:
                text = ask(url, args.model, item['prompt'], args.max_tokens, args.timeout, opener)
            except (urllib.error.URLError, http.client.HTTPException, OSError, LookupError, TypeError, AttributeError, ValueError) as exc:
                sys.exit(f'{item["id"]}: the endpoint did not answer ({exc}); {len(answers)} answers are saved in {args.out}')
            answer = read_answer(text, item['scorer'])
            answers[key] = {'family': family, 'answer': answer, 'agrees': agrees(answer, item)}
            with open(args.out, 'w', encoding='utf-8', newline='\n') as handle:
                handle.write(json.dumps(saved, ensure_ascii=False, indent=1) + '\n')
    # Only the prompts of this item file are counted: the answers file may hold answers to prompts of an earlier build.
    for family, rows in items.items():
        keys = {hashlib.sha256(item['prompt'].encode('utf-8')).hexdigest() for item in rows}
        mine = [a for key, a in answers.items() if key in keys]
        print(f"{family:16} {sum(a['agrees'] for a in mine):3} of {len(mine):3} answered items agree with the gold answer")
    return 0


if __name__ == '__main__':
    sys.exit(main())
