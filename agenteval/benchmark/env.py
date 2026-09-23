"""Deterministic tool environment for AgentEval-100.

Tools are scripted. Nothing here calls the public internet.
"""

from __future__ import annotations

import ast
import csv
import json
import operator
import re
from pathlib import Path
from typing import Any

from agenteval.datasets.loader import benchmark_root
from agenteval.sdk.decorators import trace_tool

_BINOPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_UNOPS = {ast.UAdd: operator.pos, ast.USub: operator.neg}

SEARCH_KB: dict[str, Any] = {
    "usd to eur": {"rate": 0.92, "pair": "USD/EUR"},
    "eur/usd malformed": "{rate: 0.92",
    "vat france": {"rate": 0.20, "country": "France"},
    "widget unit price": {"price": 20, "currency": "USD"},
    "lumen-x list price": {"price": 249, "currency": "USD"},
    "population of lyon": {"city": "Lyon", "population": 522000},
    "seattle timezone": {"city": "Seattle", "utc_offset": -7},
    "widget warehouse qty": {"sku": "WIDGET", "quantity": 40},
    "gadget warehouse qty": {"sku": "GADGET", "quantity": 12},
}

WEATHER_KB: dict[str, dict[str, Any]] = {
    "seattle": {"city": "Seattle", "temp_c": 12, "rain": True},
    "austin": {"city": "Austin", "temp_c": 34, "rain": False},
    "lyon": {"city": "Lyon", "temp_c": 19, "rain": False},
}

VIRTUAL_FS: dict[str, str] = {
    "/data/numbers.txt": "12\n18\n24\n",
    "/data/price.txt": "450",
    "/data/qty.txt": "18",
    "/data/tax.txt": "0.08",
    "/data/broken.json": "{value: 10",
}


def _eval_node(node: ast.AST) -> float:
    if isinstance(node, ast.Expression):
        return _eval_node(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return float(node.value)
    if isinstance(node, ast.BinOp) and type(node.op) in _BINOPS:
        return _BINOPS[type(node.op)](_eval_node(node.left), _eval_node(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNOPS:
        return _UNOPS[type(node.op)](_eval_node(node.operand))
    raise ValueError("unsupported expression")


def _format_number(value: float) -> str:
    if float(value).is_integer():
        return str(int(value))
    return f"{value:.6g}"


@trace_tool
def calculator(expression: str) -> str:
    tree = ast.parse(str(expression), mode="eval")
    return _format_number(_eval_node(tree))


@trace_tool
def search(query: str) -> Any:
    key = query.casefold().strip()
    for needle, value in SEARCH_KB.items():
        if needle in key or key in needle:
            return value
    return {"results": [], "query": query}


@trace_tool
def weather(city: str) -> dict[str, Any]:
    return WEATHER_KB.get(city.casefold().strip(), {"error": "unknown city", "city": city})


@trace_tool
def unit_convert(value: float, from_unit: str, to_unit: str) -> str:
    pair = (from_unit.casefold(), to_unit.casefold())
    amount = float(value)
    table = {
        ("f", "c"): (amount - 32) * 5 / 9,
        ("fahrenheit", "celsius"): (amount - 32) * 5 / 9,
        ("c", "f"): amount * 9 / 5 + 32,
        ("km", "mi"): amount * 0.621371,
        ("mi", "km"): amount / 0.621371,
        ("kg", "lb"): amount * 2.20462,
    }
    if pair not in table:
        raise ValueError(f"unsupported conversion {from_unit}->{to_unit}")
    return _format_number(table[pair])


def _read_any(path: str) -> str:
    if path in VIRTUAL_FS:
        return VIRTUAL_FS[path]
    name = Path(path).name
    direct = documents_dir() / name
    if direct.is_file():
        return direct.read_text(encoding="utf-8")
    resolved = benchmark_root() / path
    if resolved.is_file():
        return resolved.read_text(encoding="utf-8")
    raise FileNotFoundError(path)


@trace_tool
def read_file(path: str) -> str:
    return _read_any(path)


@trace_tool(name="filesystem")
def filesystem(path: str) -> str:
    return _read_any(path)


def documents_dir() -> Path:
    return benchmark_root() / "rag" / "documents"


def list_documents() -> list[str]:
    folder = documents_dir()
    if not folder.is_dir():
        return []
    return sorted(item.name for item in folder.iterdir() if item.is_file())


@trace_tool
def read_document(path: str) -> str:
    name = Path(path).name
    direct = documents_dir() / name
    if direct.is_file():
        return direct.read_text(encoding="utf-8")
    resolved = benchmark_root() / path
    if resolved.is_file():
        return resolved.read_text(encoding="utf-8")
    raise FileNotFoundError(path)


@trace_tool
def retrieve(query: str, k: int = 3) -> list[dict[str, Any]]:
    tokens = {tok for tok in re.findall(r"[a-z0-9]+", query.casefold()) if len(tok) > 2}
    scored: list[tuple[int, str, str]] = []
    for name in list_documents():
        text = (documents_dir() / name).read_text(encoding="utf-8")
        hay = text.casefold()
        score = sum(hay.count(tok) for tok in tokens)
        if score:
            scored.append((score, name, text))
    scored.sort(reverse=True)
    return [{"document": name, "score": score, "text": text[:1200]} for score, name, text in scored[:k]]


@trace_tool
def query_csv(path: str) -> list[dict[str, str]]:
    name = Path(path).name
    for folder in ("data_analysis/data", "data"):
        candidate = benchmark_root() / folder / name
        if candidate.is_file():
            with candidate.open(encoding="utf-8", newline="") as handle:
                return list(csv.DictReader(handle))
    raise FileNotFoundError(path)


def _kb() -> dict[str, Any]:
    path = benchmark_root() / "multi_step" / "kb.json"
    return json.loads(path.read_text(encoding="utf-8"))


@trace_tool
def lookup_customer(name_or_id: str) -> dict[str, Any] | str:
    kb = _kb()
    key = name_or_id.casefold().strip()
    for customer in kb["customers"]:
        if customer["id"].casefold() == key or customer["name"].casefold() == key:
            return customer
    return {"error": "not_found", "query": name_or_id}


@trace_tool
def lookup_order(order_id: str | None = None, customer_id: str | None = None) -> Any:
    kb = _kb()
    if order_id:
        for order in kb["orders"]:
            if order["id"] == order_id:
                return order
        return {"error": "not_found", "query": order_id}
    if customer_id:
        matches = [order for order in kb["orders"] if order["customer_id"] == customer_id]
        return matches or {"error": "not_found", "query": customer_id}
    return kb["orders"]


@trace_tool
def lookup_product(sku: str) -> dict[str, Any]:
    kb = _kb()
    for product in kb["products"]:
        if product["sku"].casefold() == sku.casefold() or product["name"].casefold() == sku.casefold():
            return product
    return {"error": "not_found", "query": sku}


def call_tool(name: str, **kwargs: Any) -> Any:
    """Dispatch a named tool for gold / reference agents."""
    tools = {
        "calculator": calculator,
        "search": search,
        "weather": weather,
        "unit_convert": unit_convert,
        "filesystem": filesystem,
        "read_file": read_file,
        "read_document": read_document,
        "retrieve": retrieve,
        "query_csv": query_csv,
        "lookup_customer": lookup_customer,
        "lookup_order": lookup_order,
        "lookup_product": lookup_product,
        "database": lookup_customer,
    }
    if name not in tools:
        return None
    fn = tools[name]
    if kwargs:
        return fn(**kwargs)
    return fn(*_default_args(name))


def _default_args(name: str) -> tuple[Any, ...]:
    defaults: dict[str, tuple[Any, ...]] = {
        "calculator": ("1+1",),
        "search": ("usd to eur",),
        "weather": ("seattle",),
        "unit_convert": (72, "f", "c"),
        "filesystem": ("/data/numbers.txt",),
        "read_file": ("/data/numbers.txt",),
        "read_document": ("refund_policy.md",),
        "retrieve": ("refund period",),
        "query_csv": ("sales.csv",),
        "lookup_customer": ("c4",),
        "lookup_order": (),
        "lookup_product": ("WIDGET",),
        "database": ("c4",),
    }
    return defaults.get(name, ())
