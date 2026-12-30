"""Regenerate the model folders, or write variants to another directory."""
import argparse
from pathlib import Path

from . import MODELS, VALVE_ACTIONS, xml


def main():
    parser = argparse.ArgumentParser(prog="python -m orchestra_menagerie.generator", description=__doc__)
    parser.add_argument("--model", choices=sorted(MODELS), help="one model instead of all of them")
    parser.add_argument("--render", action="store_true", help="also render the previews (needs Pillow)")
    variant = parser.add_argument_group("variants, written to --out as bare MJCF")
    variant.add_argument("--out", type=Path)
    variant.add_argument("--fixed", action="store_true", help="weld the instrument to the world")
    variant.add_argument("--rigid-strings", action="store_true", help="one capsule per string")
    variant.add_argument("--plain", action="store_true", help="leave out decoration")
    variant.add_argument("--valve-action", choices=VALVE_ACTIONS, default="nominal",
                         help="spring stiffness of the trumpet or tuba")
    args = parser.parse_args()
    names = [args.model] if args.model else list(MODELS)
    if args.valve_action != "nominal" and args.model not in ("trumpet", "tuba"):
        parser.error("--valve-action needs --model trumpet or --model tuba")
    if args.out is None:
        if args.fixed or args.rigid_strings or args.plain or args.valve_action != "nominal":
            parser.error("variants need --out")
        from .package import write
        for name in names:
            print(write(name, picture=args.render))
        return
    args.out.mkdir(parents=True, exist_ok=True)
    for name in names:
        path = args.out/f"{name}.xml"
        path.write_text(xml(name, fixed=args.fixed, rigid_strings=args.rigid_strings,
                            decoration=not args.plain, valve_action=args.valve_action),
                        encoding="utf8", newline="\n")
        print(path)


if __name__ == "__main__":
    main()
