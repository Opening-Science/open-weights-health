#!/usr/bin/env python3
"""The blind read: one person answers a sample of prompts without seeing any label. Standard library only.

    python hand_check.py --reader NAME          # read the sample in the terminal, one prompt at a time
    python hand_check.py --score                # compare the answers with the labels and print the agreement
    python hand_check.py --score --from FILE    # the same, for answers typed into a copy of handcheck-sample.json
    python hand_check.py --take FILE            # keep the answers of such a copy as handcheck.json

handcheck-sample.json holds prompts and the sha256 of each prompt, in an order that follows no family,
and nothing else: no gold answer, no item id, no family, no stratum, no model answer. The reading
loop shows each prompt as a model sees it, asks for a letter (or a number for a prompt without
options) and an optional note, and saves after every prompt into handcheck.json, so a sitting can be
stopped and continued. It never opens the item file. An answer it cannot read as a letter or a
number is asked for again, so a slip of the keyboard is never counted as a disagreement.

The builder is the only judge. Whenever it runs it compares each answer in handcheck.json with the
label of the item that has that prompt, and an item the reader disagreed on is removed from the set,
with the reason in dropped.json. The reader's answers can take an item out of the set and can
never change its label, a letter the prompt does not offer counts as no answer, and a row
counts only while the prompt is the one that was read. --score runs the builder in memory, prints
what it found and writes nothing, so it can be run as often as wanted. Only the reading loop and
--take write handcheck.json, and --take never replaces a file that is already there.
"""
import argparse
import importlib.util
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def builder_module():
    spec = importlib.util.spec_from_file_location('health_records_build_set', HERE / 'build_set.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def write_json(path, data):
    with open(path, 'w', encoding='utf-8', newline='\n') as handle:
        handle.write(json.dumps(data, ensure_ascii=False, indent=1) + '\n')


def letters_of(prompt):
    """The option letters a prompt offers; empty for a prompt that asks for a number."""
    return re.findall(r'^([A-E])\. ', prompt.split('\nQuestion: ')[-1], re.M)


def read_loop(sample, saved, reader, read_answer, ask=input, out=print):
    """Show the prompts not yet read, one at a time, and yield the saved state after each answer."""
    done = {row['prompt_sha256'] for row in saved['rows']}
    saved['reader'] = reader
    todo = [row for row in sample['rows'] if row['prompt_sha256'] not in done]
    for number, row in enumerate(todo, 1):
        out('\n' + '=' * 78)
        out(f'Prompt {len(done) + number} of {len(sample["rows"])}\n')
        out(row['prompt'])
        letters = letters_of(row['prompt'])
        while True:
            answer = ask('\nYour answer (a letter, or a number; q to stop): ').strip()
            if answer.lower() == 'q':
                return
            read = read_answer('choice' if letters else 'math', answer)
            if read is not None and (not letters or read in letters):
                break
            out(f"Please type one of {', '.join(letters)}." if letters else 'Please type a number, for example 5.4.')
        note = ask('Note (optional, Enter to skip): ').strip()
        saved['rows'].append({'prompt_sha256': row['prompt_sha256'], 'reader_answer': answer, 'reader_note': note or None})
        yield saved


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--dir', type=Path, default=HERE)
    parser.add_argument('--reader', help='name or initials of the person reading; it is saved in handcheck.json')
    parser.add_argument('--score', action='store_true', help='compare the answers with the labels')
    parser.add_argument('--from', dest='source', type=Path, help='a filled copy of handcheck-sample.json to score')
    parser.add_argument('--take', type=Path, help='a filled copy of handcheck-sample.json to keep as handcheck.json')
    args = parser.parse_args(argv)
    if sys.version_info < (3, 10):
        sys.exit('hand_check.py needs Python 3.10 or newer')
    build_set = builder_module()
    target = args.dir / 'handcheck.json'

    def answered(path):
        filled = read_json(path)
        return {'reader': filled.get('reader'), 'rows': [
            {'prompt_sha256': r['prompt_sha256'], 'reader_answer': r.get('reader_answer'), 'reader_note': r.get('reader_note')}
            for r in filled['rows'] if r.get('reader_answer') not in (None, '')]}

    if args.take:
        if target.exists():
            sys.exit(f'{target} exists and is not replaced; move it away first if these answers are to take its place')
        saved = answered(args.take)
        write_json(target, saved)
        print(f"saved {len(saved['rows'])} answers as {target}. Next: python hand_check.py --score")
        return 0
    if args.score:
        if args.source:
            saved = answered(args.source)
        elif target.exists():
            saved = read_json(target)
        else:
            sys.exit('no handcheck.json yet: run python hand_check.py --reader NAME first')
        files = build_set.build(read_json(args.dir / 'records.json'), read_json(args.dir / 'config.json'), saved)
        hand = json.loads(files['report.json'])['hand_check']
        removed = json.loads(files['dropped.json']).get('the hand check disagreed with the label', [])
        print(f"{hand['rows']} rows: agreed on {hand['agreed']}, disagreed on {hand['disagreed']}, "
              f"{hand['unreadable']} not readable, {hand['unanswered']} without an answer, "
              f"{hand['rows_for_a_changed_or_gone_item']} for a prompt that is no longer in the set")
        for family, part in hand['by_family'].items():
            print(f"  {family:16} agreed on {part['agreed']} of {part['read']}")
        if removed:
            print(f'the builder removes {len(removed)} items, by candidate key: ' + ', '.join(removed))
        print('Nothing was written.' + (f' To keep these answers: python hand_check.py --take {args.source}' if args.source else
                                        ' To apply the read to the set: python build_set.py . --write'))
        return 0
    if not args.reader:
        parser.error('give --reader NAME to read, or --score')
    sample = read_json(args.dir / 'handcheck-sample.json')
    saved = read_json(target) if target.exists() else {'reader': args.reader, 'rows': []}
    for state in read_loop(sample, saved, args.reader, build_set.read_reader_answer):
        write_json(target, state)
    print(f'\n{len(saved["rows"])} of {len(sample["rows"])} read. Next: python hand_check.py --score')
    return 0


if __name__ == '__main__':
    sys.exit(main())
