import json
from pathlib import Path
from collections import Counter

DATA_FILE = Path(__file__).parent / "data" / "intents.json"

def main():
    intents = json.loads(DATA_FILE.read_text(encoding="utf-8"))

    checks = {
        "valid_id": 0,
        "valid_profile": 0,
        "valid_text": 0,
        "valid_expect": 0
    }

    errors = []
    diets = Counter()
    cities = Counter()

    for item in intents:
        iid = item.get("id", "?")

        if isinstance(item.get("id"), int):
            checks["valid_id"] += 1
        else:
            errors.append(f"Intent {iid}: invalid ID")

        profile = item.get("profile", {})
        if (
            profile.get("diet") in {"veg", "jain", "eggetarian", "nonveg"}
            and isinstance(profile.get("allergens"), list)
            and isinstance(profile.get("city"), str)
            and profile.get("city").strip()
        ):
            checks["valid_profile"] += 1
        else:
            errors.append(f"Intent {iid}: invalid profile")

        if isinstance(item.get("text"), str) and item["text"].strip():
            checks["valid_text"] += 1
        else:
            errors.append(f"Intent {iid}: missing user request")

        if isinstance(item.get("expect"), dict) and item["expect"]:
            checks["valid_expect"] += 1
        else:
            errors.append(f"Intent {iid}: missing expected behavior")

        if profile.get("diet"):
            diets[profile["diet"]] += 1
        if profile.get("city"):
            cities[profile["city"]] += 1

    total = len(intents)
    passed = sum(checks.values())
    possible = total * len(checks)

    print("=" * 55)
    print("TWIGGY GENIE - DATASET EVALUATION")
    print("=" * 55)
    print(f"Total intent scenarios: {total}")

    for name, count in checks.items():
        print(f"{name}: {count}/{total}")

    print(f"\nDataset validation: {passed}/{possible} checks")
    print(f"Validation rate: {passed / possible * 100:.1f}%" if possible else "No data")

    print("\nDiet distribution:")
    for name, count in diets.items():
        print(f"  {name}: {count}")

    print("\nCity distribution:")
    for name, count in cities.items():
        print(f"  {name}: {count}")

    if errors:
        print("\nIssues:")
        for error in errors:
            print("  -", error)
    else:
        print("\nAll dataset records passed structural validation.")

    print("\nNOTE: This validates the evaluation dataset,")
    print("not live agent accuracy, tool calls, or latency.")

if __name__ == "__main__":
    main()
