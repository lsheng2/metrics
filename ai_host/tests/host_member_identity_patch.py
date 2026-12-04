"""Prepare the one diagnostic copy, without changing its frozen native oracle."""
import ast


def instrument_n5_entry(source):
    original = ast.parse(source)
    functions = [node for node in original.body
                 if isinstance(node, ast.FunctionDef) and node.name == "observer_close"]
    if len(functions) != 1 or any(
            isinstance(node, ast.Name) and node.id == "capture_host_members"
            for node in ast.walk(original)):
        raise ValueError("Missing, ambiguous or already instrumented N5 entry")
    matches = [
        (index, node) for index, node in enumerate(functions[0].body)
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call)
        and isinstance(node.value.func, ast.Name) and node.value.func.id == "publish"
        and len(node.value.args) > 1 and isinstance(node.value.args[1], ast.Constant)
        and node.value.args[1].value == "before-close-observation"
    ]
    if len(matches) != 1:
        raise ValueError("The original before-close observation boundary must be unique")
    index, marker = matches[0]
    newline = "\r\n" if "\r\n" in source else "\n"
    indent = " " * marker.col_offset
    insertion = newline.join((
        indent + "from ai_host.tests.host_member_identity import capture_host_members",
        indent + "capture_host_members(observer, before, deadline=deadline - 5,",
        indent + '                     output=directory / "inner-member-identity.json")',
        "",
    ))
    lines = source.splitlines(keepends=True)
    lines.insert(marker.end_lineno, insertion)
    patched = "".join(lines)
    checked = ast.parse(patched)
    function = next(node for node in checked.body
                    if isinstance(node, ast.FunctionDef) and node.name == "observer_close")
    del function.body[index + 1:index + 3]
    if ast.dump(checked, include_attributes=False) != ast.dump(original, include_attributes=False):
        raise ValueError("Diagnostic copy changed code beyond its two inserted statements")
    return patched
