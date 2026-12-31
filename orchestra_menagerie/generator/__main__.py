"""Regenerate the model folders, or write variants to another directory."""
import argparse
from pathlib import Path

from ..keywork import KEYWORK
from . import MODELS, STRAINERS, VALVE_ACTIONS, xml


def main():
    parser = argparse.ArgumentParser(prog="python -m orchestra_menagerie.generator", description=__doc__)
    parser.add_argument("--model", choices=sorted(MODELS), help="one model instead of all of them")
    parser.add_argument("--render", action="store_true", help="also render the previews (needs Pillow)")
    variant = parser.add_argument_group("variants, written to --out as bare MJCF")
    variant.add_argument("--out", type=Path)
    variant.add_argument("--fixed", action="store_true", help="weld the instrument to the world")
    strings = variant.add_mutually_exclusive_group()
    strings.add_argument("--rigid-strings", action="store_true", help="one capsule per string")
    strings.add_argument("--training-strings", action="store_true",
                         help="only the bowed instruments, with sprung strings that run at 1 ms steps")
    strings.add_argument("--intermediate-strings", action="store_true",
                         help="only the bowed instruments, with a stretchable grid at 0.2 ms steps")
    variant.add_argument("--full-keys", action="store_true",
                         help="only piccolo, flute, oboe, clarinet and bassoon, with a key for every semitone")
    variant.add_argument("--plain", action="store_true", help="leave out decoration")
    variant.add_argument("--valve-action", choices=VALVE_ACTIONS, default="nominal",
                         help="spring stiffness of the trumpet or tuba")
    variant.add_argument("--strainer", choices=STRAINERS, default="on",
                         help="off drops the wires of the snare drum clear of the head")
    variant.add_argument("--ring", type=float, nargs=3, metavar=("X", "Z", "INNER"),
                         help="place and inner width of the ring on the trumpet's third slide, in mm")
    args = parser.parse_args()
    names = [args.model] if args.model else list(MODELS)
    if args.training_strings or args.intermediate_strings:
        names = [name for name in names if MODELS[name]["family"] == "bowed"]
        if not names:
            parser.error("training and intermediate strings need a bowed instrument")
    if args.full_keys:
        names = [name for name in names if name in KEYWORK]
        if not names:
            parser.error("--full-keys needs a piccolo, flute, oboe, clarinet or bassoon")
    if args.valve_action != "nominal" and args.model not in ("trumpet", "tuba"):
        parser.error("--valve-action needs --model trumpet or --model tuba")
    if args.strainer != "on" and args.model != "snare_drum":
        parser.error("--strainer needs --model snare_drum")
    if args.ring and args.model != "trumpet":
        parser.error("--ring needs --model trumpet")
    if args.out is None:
        if (args.fixed or args.rigid_strings or args.training_strings or args.intermediate_strings
                or args.full_keys or args.plain or args.valve_action != "nominal" or args.strainer != "on"
                or args.ring):
            parser.error("variants need --out")
        from .package import write
        for name in names:
            print(write(name, picture=args.render))
        return
    args.out.mkdir(parents=True, exist_ok=True)
    for name in names:
        path = args.out/f"{name}.xml"
        path.write_text(xml(name, fixed=args.fixed, rigid_strings=args.rigid_strings,
                            training_strings=args.training_strings,
                            intermediate_strings=args.intermediate_strings, full_keys=args.full_keys,
                            decoration=not args.plain, valve_action=args.valve_action,
                            strainer=args.strainer, ring=args.ring),
                        encoding="utf8", newline="\n")
        print(path)


if __name__ == "__main__":
    main()
