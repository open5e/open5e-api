"""Set alignment on a5e-mm and bfrd Creature fixtures, which the v1 to v2
conversion set to a "chaotic evil" placeholder (#1002).

Neither book gives an alignment in its stat blocks. Some a5e-mm creatures have
an alignment trait instead, such as the Balor's "Chaotic Evil: The balor
radiates a Chaotic and Evil aura." Their alignment is read from the aura in
that trait, e.g. "chaotic evil", "evil", or "evil or good". Every other
creature in these books gets a null alignment, including the Forgotten God,
whose trait doesn't name a single aura.

Re-runnable, and works on the JSON files directly, so no database is needed:
    uv run python scripts/data_manipulation/fix_creature_alignments.py
    uv run python scripts/data_manipulation/fix_creature_alignments.py --check
"""
import argparse
import json
import os
import re
import sys
from collections import Counter

DATA_DIR = 'data/v2'
DOCUMENT_DIRS = [
    os.path.join(DATA_DIR, 'en-publishing', 'a5e-mm'),
    os.path.join(DATA_DIR, 'kobold-press', 'bfrd'),
]

AXIS = r'(?:Lawful|Chaotic|Good|Evil)'
# "radiates a Chaotic and Evil aura", "radiates an Evil aura",
# "radiates either an Evil or Good aura".
AURA = re.compile(
    r'radiates (?:either )?an? (' + AXIS + r'(?: (?:and|or) ' + AXIS + r')?) aura')


def alignment_from_traits(traits):
    """Map each creature key to the alignment named by its alignment trait."""
    alignments = {}
    for trait in traits:
        match = AURA.search(trait['fields']['desc'])
        if match:
            alignments[trait['fields']['parent']] = match.group(1).replace(' and ', ' ').lower()
    return alignments


def read_fixture(path):
    """Load a fixture and work out how to write it back without reformatting it."""
    with open(path, encoding='utf-8') as f:
        raw = f.read()
    objects = json.loads(raw)
    for style in (standard_style, django_style):
        text = style(objects)
        if raw in (text, text + '\n'):
            return objects, style, raw.endswith('\n')
    raise ValueError(f'{path} is not in a recognised fixture format.')


def standard_style(objects):
    return json.dumps(objects, indent=2, sort_keys=True, ensure_ascii=False)


def django_style(objects):
    return '[\n' + ',\n'.join(
        json.dumps(o, indent=2, sort_keys=True, ensure_ascii=False) for o in objects) + '\n]'


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('--check', action='store_true',
                        help='Report changes without writing them; exit 1 if any are needed.')
    args = parser.parse_args()

    total_changed = 0
    for document_dir in DOCUMENT_DIRS:
        creature_path = os.path.join(document_dir, 'Creature.json')
        trait_path = os.path.join(document_dir, 'CreatureTrait.json')
        with open(trait_path, encoding='utf-8') as f:
            alignments = alignment_from_traits(json.load(f))
        creatures, style, trailing_newline = read_fixture(creature_path)

        changed = 0
        for creature in creatures:
            alignment = alignments.get(creature['pk'])
            if creature['fields']['alignment'] != alignment:
                creature['fields']['alignment'] = alignment
                changed += 1

        counts = Counter(c['fields']['alignment'] for c in creatures)
        print(f'{creature_path}: {changed} of {len(creatures)} creatures changed; '
              + ', '.join(f'{a}: {n}' for a, n in counts.most_common()))

        if changed and not args.check:
            with open(creature_path, 'w', encoding='utf-8') as f:
                f.write(style(creatures) + ('\n' if trailing_newline else ''))
        total_changed += changed

    if args.check and total_changed:
        sys.exit(1)


if __name__ == '__main__':
    main()
