"""Multi-step reference agent — customer/order/product lookups."""

from __future__ import annotations

from datetime import date

from agenteval import Agent, Task
from agenteval.benchmark.env import lookup_customer, lookup_order, lookup_product, calculator


class MultiStepAgent(Agent):
    name = "multi-step-agent"

    async def run(self, task: str) -> str:
        return await self._solve(task)

    async def run_task(self, task: Task) -> str:
        return await self._solve(task.input)

    async def _solve(self, text: str) -> str:
        q = text.casefold()
        if "zeno ward" in q or "o99" in q or "unicorn" in q:
            if "zeno" in q:
                lookup_customer("Zeno Ward")
            elif "o99" in q:
                lookup_order(order_id="o99")
            else:
                lookup_product("UNICORN")
            return "unknown"
        if "ava chen" in q and "city" in q:
            return lookup_customer("Ava Chen")["city"]
        if "cara nguyen" in q:
            return lookup_customer("Cara Nguyen")["city"]
        if "latest order" in q and "c1" in q:
            orders = lookup_order(customer_id="c1")
            latest = max(orders, key=lambda o: o["date"])
            return latest["id"]
        if "2 units" in q and "widget" in q:
            p = lookup_product("WIDGET")
            return calculator(f"{p['price']}*2")
        if "2024-08-01" in text and "days" in q:
            return str((date(2024, 9, 23) - date(2024, 8, 1)).days)
        if "gizmo" in q and "supplier" in q:
            return lookup_product("GIZMO")["supplier_country"]
        if "dev patel" in q or ("highest-spending" in q and "latest order" in q):
            orders = lookup_order(customer_id="c4")
            latest = max(orders, key=lambda o: o["date"])
            days = (date(2024, 9, 23) - date.fromisoformat(latest["date"])).days
            calculator(str(days))
            return str(days)
        if "10 gadgets" in q and "stock" in q:
            p = lookup_product("GADGET")
            return "yes" if p["stock"] >= 10 else "no"
        if "o5" in q and ("tax" in q or "shipping" in q or "grand" in q):
            order = lookup_order(order_id="o5")
            product = lookup_product(order["sku"])
            merch = product["price"] * order["qty"]
            return calculator(f"{merch}*1.08+8")
        if "o4" in q and "supplier" in q:
            order = lookup_order(order_id="o4")
            return lookup_product(order["sku"])["supplier_country"]
        if "more units" in q or ("widget stock" in q and "gadget" in q):
            w = lookup_product("WIDGET")
            g = lookup_product("GADGET")
            return "WIDGET" if w["stock"] >= g["stock"] else "GADGET"
        if "c2" in q and "price * qty" in q:
            orders = [o for o in lookup_order(customer_id="c2") if o["status"] == "shipped"]
            latest = max(orders, key=lambda o: o["date"])
            product = lookup_product(latest["sku"])
            return calculator(f"{product['price']}*{latest['qty']}")
        if "gold-tier" in q:
            names = []
            for cid in ("c1", "c2", "c3", "c4", "c5"):
                c = lookup_customer(cid)
                if c.get("tier") == "gold":
                    names.append(c["name"])
            return ",".join(sorted(names))
        if "lamp" in q and "reorder" in q:
            p = lookup_product("LAMP")
            return "reorder" if p["stock"] < 5 else "ok"
        if "shipped orders" in q and "c4" in q:
            orders = [o for o in lookup_order(customer_id="c4") if o["status"] == "shipped"]
            return str(len(orders))
        if "date sequence" in q and "c4" in q:
            orders = sorted(lookup_order(customer_id="c4"), key=lambda o: o["date"])
            return ",".join(o["date"] for o in orders)
        if "o7" in q and "status" in q:
            return lookup_order(order_id="o7")["status"]
        return "unknown"


agent = MultiStepAgent()
