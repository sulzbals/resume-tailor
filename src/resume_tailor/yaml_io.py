"""Strict YAML reading, shared by the knowledge base, configuration and content files."""

from typing import Any

import yaml
from pydantic import ValidationError


class YamlFormatError(Exception):
    """The text is not valid UTF-8 YAML, or repeats a key."""


class _StrictLoader(yaml.SafeLoader):
    """PyYAML silently keeps the last of two equal keys; this loader rejects them."""

    def construct_mapping(self, node: yaml.MappingNode, deep: bool = False) -> dict:
        seen = set()
        for key_node, _ in node.value:
            if isinstance(key_node, yaml.ScalarNode):
                if key_node.value in seen:
                    raise yaml.constructor.ConstructorError(
                        None, None, f"key '{key_node.value}' is repeated", key_node.start_mark
                    )
                seen.add(key_node.value)
        return super().construct_mapping(node, deep)


def parse_yaml(data: bytes) -> Any:
    try:
        return yaml.load(data.decode("utf-8"), Loader=_StrictLoader)  # noqa: S506 (safe subclass)
    except UnicodeDecodeError as error:
        raise YamlFormatError("the file is not UTF-8 text") from error
    except yaml.YAMLError as error:
        mark = getattr(error, "problem_mark", None)
        where = f" (line {mark.line + 1})" if mark else ""
        problem = getattr(error, "problem", None) or str(error)
        raise YamlFormatError(f"{problem}{where}") from error


def dump_yaml(data: Any) -> str:
    return yaml.safe_dump(data, allow_unicode=True, sort_keys=False, width=100)


def describe(error: ValidationError) -> str:
    """Name each invalid field, without repeating its value."""
    return "; ".join(
        f"{'.'.join(str(part) for part in item['loc']) or 'file'}: {item['msg']}"
        for item in error.errors()
    )
