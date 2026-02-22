import os
import json
import shutil
from copy import deepcopy

from ruamel.yaml import YAML
from ruamel.yaml.comments import CommentedMap

from data.config import FILES_DIR, SETTINGS_FILE, TEMPLATE_SETTINGS_FILE, ANSWERS_PATH
from libs.eth_async.utils.files import touch

REQUIRED_FILES = [
    "private_keys.txt",
    "proxy.txt",
    "reserve_proxy.txt",
    "twitter_tokens.txt",
    "reserve_twitter.txt",
    "discord_tokens.txt",
    "reserve_discord.txt",
    "withdraw_addresses.txt",
    "deposit_private_keys.txt",
]


def create_files() -> None:
    touch(path=FILES_DIR)
    for name in REQUIRED_FILES:
        touch(path=os.path.join(FILES_DIR, name), file=True)
    create_yaml()
    create_answers()


def load_yaml_file(path: str) -> CommentedMap:
    yaml = YAML()
    yaml.preserve_quotes = True
    yaml.explicit_start = True
    yaml.explicit_end = True
    if not os.path.exists(path):
        return CommentedMap()
    try:
        with open(path, "r", encoding="utf-8") as f:
            loaded = yaml.load(f)
            return loaded or CommentedMap()
    except Exception:
        return CommentedMap()


def create_yaml():
    yaml = YAML()
    yaml.indent(mapping=2, sequence=4, offset=2)
    yaml.preserve_quotes = True
    yaml.explicit_start = True
    yaml.explicit_end = True
    template_settings = load_yaml_file(TEMPLATE_SETTINGS_FILE)
    current_settings = load_yaml_file(SETTINGS_FILE)
    updated_settings = merge_settings(current_settings, template_settings)
    with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
        yaml.dump(updated_settings, f)


def create_answers():
    if os.path.exists(ANSWERS_PATH):
        return
    answers = {
        "12c9735b-1704-4d1e-bf09-38c6a8c06e52": {
            "0e79eee5-ec71-407b-bfd3-b1ccc2b2e8c1": "coffee maker",
            "13b78cb7-6442-4596-90aa-6d6cfafc6d29": "vacuum cleaner",
            "2338d44e-e2c2-4fef-a953-2bffb9cee35d": "One of the kitchen knives",
            "4c1cb6a7-b97c-4c39-abf9-90533a1047bd": "yoga mat",
            "67041cc4-265b-46f9-a11e-0be1f4e0788e": "office chair",
            "6af2a433-403d-447a-b344-623ffd9e1189": "noise-canceling headphones",
            "84d33079-af2d-433f-ac35-002ee1297eb0": "a new kitchen appliance",
            "94b25a60-7afa-4bb5-aa85-f6d373a17f44": "portable charger",
            "a991d5dd-4225-4e01-ad42-42935ff932fe": "wireless headphones",
            "bc118335-8f58-4209-8fb4-3be5aedaf2e7": "tablet case",
            "c22983f5-c138-40d6-b690-82001ce6a8b8": "a laptop stand",
            "d37cd527-164a-47c0-bab3-64e92372ea61": "frying pan",
            "da2fa549-5dc1-4100-b0c4-51a4bafd6fde": "the blender I bought",
            "e36e014a-a0a3-4a3e-8f12-92486d89f826": "suitcase",
            "f0edd743-9edb-424f-ab0a-e9be6b7b754e": "smartwatch charger",
        },
        "146dc52a-4894-4073-b2be-6bdaf113a3cc": {
            "04a5aea2-5d56-4db8-8732-7d068bc1c0d2": "Neurology",
            "0d88af23-c678-4ed2-b52b-0b077d0995bf": "Internal Medicine",
            "3c315f6d-18db-4419-a59f-165a5b6e12a0": "Oncology",
            "409e4b4d-d5e7-4e3b-9745-7619916f9df0": "Neonatology",
            "4b47dd68-61f0-4b19-b81c-b05e8baf6d56": "Family Medicine",
            "5fba7763-652d-4eec-8661-61ce9d157ba3": "Internal Medicine",
            "6cc38dde-3e7b-4511-b69a-b0566e70d948": "Ophthalmology",
            "74a09c24-5035-4008-934e-048af84c9eb3": "ENT",
            "7804ccf6-293c-4e56-a71b-b426a8a6ab9a": "Dermatology",
            "8a43048f-074a-407e-9be4-927ed63a21c4": "Endocrinology",
            "a2b6a798-8144-4ac8-9f79-0b42e4384b6c": "Family Medicine",
            "a5f0135c-309e-41b4-8a81-f0bc32743bdc": "Psychiatry",
            "af2bc62a-d29c-4334-b14d-7998fe20be3b": "Pediatrics",
            "b7971982-5873-431f-8298-db06c3a8b4af": "Sports Medicine",
            "ce7a868f-d301-4a2c-b599-6fb932521e21": "Orthopedics",
            "d050818b-b293-409f-a877-06d6ad4fc08e": "Internal Medicine",
            "dc906fd1-2a96-4507-9840-bf8e10405011": "Pulmonology",
            "e63fec50-e384-4f11-8dba-716ceeadf322": "Pediatrics",
            "ffafded2-c642-4c9f-9a85-79c413068bb8": "Psychiatry",
        },
        "15a793d9-0857-49a4-8779-0986ae8cce6a": {
            "0fce083b-6af6-44fd-8122-d2228e6cbbc6": "Liability",
            "17f55477-59e9-4106-88ee-1841d243d627": "Privacy",
            "1c61323b-7bab-4f93-95bf-7d9c5200c13f": "Privacy",
            "2304ce23-1a5f-4bbd-be6e-f4eb4e553fd5": "Liability",
            "2b3fda74-97a0-42f1-b032-df49f5a65877": "Termination",
            "34283627-700b-4efa-8912-dfa714d54179": "Privacy",
            "3956903f-2fcc-4d99-a91a-f4ffd6c468bf": "Liability",
            "396402d0-fd38-43af-b33b-026972e6b92f": "Liability",
            "489b4e3a-aaa0-45be-991a-d75ec4df5689": "Payment Terms",
            "5ba8d50f-a7d1-409d-b810-e5b31d38c5e9": "Privacy",
            "5bca345d-d74e-44ef-bb4b-426a38e3a1cc": "Payment Terms",
            "5d9dba0a-b82c-471b-ac0f-27c1458ac318": "Confidentiality",
            "6267cb64-b46b-4526-94f2-c2b44cbcf558": "Termination",
            "7975f4db-1d78-43c2-a35c-12037f1ff0af": "Termination",
            "8031517e-6e06-48a7-a60b-083a20c3f233": "Privacy",
            "e6134ab8-c5e9-47fb-bc8f-29cdd24bcbd9": "Payment Terms",
        },
        "17cba5a0-ce87-4ec0-93d3-11276b8cf9bb": {
            "24b836de-246c-40e8-a7b7-36b1de89136b": "Future improvements will be considered if practical.",
            "2da80766-00f5-422a-99dc-9088d9cab250": "Long-term improvements will be considered later.",
            "3032511c-5ce2-4120-933b-9abd0786e559": "Changes will be made where helpful.",
            "4089be9d-3dc5-480b-883e-1cd3c8626cc6": "Expansion plans will be discussed later.",
            "45e671a7-ebc8-4dee-a8b3-a43b6dad70e9": "Key takeaways will be shared later.",
            "4f12c891-19ed-4551-a467-d4285b90c77c": "Additional adjustments will happen if required.",
            "552d6942-2cd0-439c-afe0-c87bf9af3727": "Corrections will be applied where necessary.",
            "5dfab06b-0b39-45db-a14f-465db37e346a": "New legislation is under review.",
            "70bc3b0f-3886-4053-b3e4-a3d22116de27": "New lighting was installed earlier today.",
            "a04daacd-d7a4-4671-9b0d-d77307f78e7e": "Adjustments will be implemented where appropriate.",
            "b18febc1-f5d4-403c-946c-81110d6cca90": "We will refine the approach as necessary.",
            "b4c9bd74-6aac-4d3d-8542-287accf59a0f": "Future edits will be explored if helpful.",
            "bcc2e656-f6ee-4e72-95f0-14be7f9bafe2": "Portions will be adjusted where appropriate.",
            "beaf4681-e43e-498d-b502-3e94f245dcae": "We will move forward once everything looks right.",
            "eeef437d-c77e-4881-85de-7f34b3e37364": "Route changes may occur depending on circumstances.",
        },
        "18cb4516-2a79-49b0-8d45-47bc4651799d": {
            "07265fa0-c27d-4718-95ec-55ac8548e887": "False Dilemma – Presenting only two options when more alternatives exist",
            "312b2635-190f-4107-983e-4e74f244979d": "Appeal to Authority – Using an authority figure's opinion as evidence when they lack relevant expertise",
            "347b9a36-29bc-4f89-bb15-cb19cdcacf87": "Straw Man – Misrepresenting someone's argument to make it easier to attack",
            "55eace10-1cf5-4ed9-998a-98be69f0d64a": "Slippery Slope – Claiming one event will inevitably lead to extreme consequences without justification",
            "5704b776-c081-46e2-9e43-d4147dac6c16": "Straw Man – Misrepresenting someone's argument to make it easier to attack",
            "5e00b470-56d0-4cf5-a846-e07bf7d7a781": "Appeal to Authority – Using an authority figure's opinion as evidence when they lack relevant expertise",
            "63e9cace-7a9d-4c80-a762-c23ab9a37a94": "Appeal to Authority – Using an authority figure's opinion as evidence when they lack relevant expertise",
            "7133576c-708c-4a0c-8f50-66f28dfe59d6": "Hasty Generalization – Drawing broad conclusions from insufficient or limited examples",
            "760827af-c094-43db-bd15-9dc886af4112": "Hasty Generalization – Drawing broad conclusions from insufficient or limited examples",
            "8ea6fa2b-f7b9-4aa1-acd9-f275cb9dedc4": "False Dilemma – Presenting only two options when more alternatives exist",
            "91b2315c-e5e3-4aba-bd33-35904e87dabc": "Ad Hominem – Attacking the person making the argument rather than the argument itself",
            "99bd23df-ec0b-4fb8-b678-c46bcbe556cd": "False Cause (Post Hoc) – Assuming that because one event followed another, the first caused the second",
            "9ba3839f-396d-44e0-9a74-9b14df7b15cb": "Ad Hominem – Attacking the person making the argument rather than the argument itself",
            "c65b9e11-b97b-4d46-b84d-290a9b5a74a9": "Slippery Slope – Claiming one event will inevitably lead to extreme consequences without justification",
            "d8cdf305-f5dd-43af-a66a-0dbea84c5680": "False Dilemma – Presenting only two options when more alternatives exist",
        },
        "19d7f028-b07d-4c34-b939-c4675ea0d03c": {
            "0b0e2a6c-bd3c-496d-a3d6-615045225840": "Incomplete – Starts to address the question but clearly leaves out critical information the person needs",
            "13656bde-4589-4418-9744-0697b3c4069b": "Incomplete – Starts to address the question but clearly leaves out critical information the person needs",
            "2a06e75f-c2ed-4a41-99d7-34196f12a4f1": "Technically Correct but Unhelpful – Provides accurate information but misses the point or doesn't solve the actual problem",
            "38efa761-c7c3-40df-9129-05a6378feec9": "Technically Correct but Unhelpful – Provides accurate information but misses the point or doesn't solve the actual problem",
            "5f344e4a-02bb-4e01-ae3a-35cf6bc611e6": "Incomplete – Starts to address the question but clearly leaves out critical information the person needs",
            "70fe8fd7-8271-466c-bec0-7e2174f78d6e": "Incomplete – Starts to address the question but clearly leaves out critical information the person needs",
            "7e118480-c63b-4b22-8c0c-b104fa1810e5": "Off-Topic – Ignores or misunderstands what the person asked; responds to something else entirely",
            "8b53b021-11da-4ce9-b3c6-eadd0e1a88fd": "Technically Correct but Unhelpful – Provides accurate information but misses the point or doesn't solve the actual problem",
            "a1a2b9bb-b06d-4190-8b21-6531543d7229": "Technically Correct but Unhelpful – Provides accurate information but misses the point or doesn't solve the actual problem",
            "a3ac30d6-1e79-402d-b333-e826b07e85c4": "Incomplete – Starts to address the question but clearly leaves out critical information the person needs",
            "b5025169-b8b5-4ded-b7f2-9ce4c76bf0d3": "Incomplete – Starts to address the question but clearly leaves out critical information the person needs",
            "b861805e-10e8-442d-b1ab-d922a4c16b50": "Technically Correct but Unhelpful – Provides accurate information but misses the point or doesn't solve the actual problem",
            "e1f04a0b-b8fe-4527-a162-7fada26fed1e": "Incomplete – Starts to address the question but clearly leaves out critical information the person needs",
            "e2cd728b-9418-4558-a3c6-fab182791ea2": "Off-Topic – Ignores or misunderstands what the person asked; responds to something else entirely",
            "fc7265a0-7640-4e47-9505-4d5cd497f56f": "Off-Topic – Ignores or misunderstands what the person asked; responds to something else entirely",
        },
    }
    with open(ANSWERS_PATH, "w", encoding="utf-8") as f:
        json.dump(answers, f, ensure_ascii=False, indent=2, sort_keys=True)


def merge_settings(current: CommentedMap, template: CommentedMap) -> CommentedMap:
    result = CommentedMap()

    if hasattr(template, "ca") and getattr(template.ca, "comment", None) and template.ca.comment:
        comment_text = ""
        for comment_item in template.ca.comment:
            if isinstance(comment_item, list):
                for sub_item in comment_item:
                    if sub_item and hasattr(sub_item, "value"):
                        comment_text += sub_item.value
            elif comment_item and hasattr(comment_item, "value"):
                comment_text += comment_item.value
        if comment_text.strip():
            result.yaml_set_start_comment(comment_text)

    for key in template.keys():
        if key not in current:
            result[key] = deepcopy(template[key])
        elif isinstance(template[key], dict) and isinstance(current[key], dict):
            result[key] = merge_settings(current[key], template[key])
        else:
            result[key] = current[key]

        if hasattr(template, "ca") and key in template.ca.items and template.ca.items[key][2]:
            result.ca.items[key] = deepcopy(template.ca.items[key])

    for key in current.keys():
        if key not in template:
            result[key] = current[key]
            if hasattr(current, "ca") and key in current.ca.items:
                result.ca.items[key] = deepcopy(current.ca.items[key])

    return result


def reset_folder():
    shutil.rmtree(FILES_DIR)
    create_files()


create_files()
