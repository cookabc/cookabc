import json
from pathlib import Path


BOOK = json.loads(Path(__file__).with_name("street-snapshot.json").read_text())
CHOICES = ("order-limit", "order-market", "order-wait")


def money(cents):
    sign = "−" if cents < 0 else ""
    return f"{sign}${abs(cents)//100:,}.{abs(cents)%100:02}"


def change(cents):
    return ("+" if cents > 0 else "") + money(cents)


def link():
    return f"https://kachi-game.vercel.app/?seed={BOOK['seed']}&tier={BOOK['tier']}&focus=orders"


def validate(book):
    if not 1 <= book["seed"] < 2**32 or book["tier"] != "practice":
        raise ValueError("Invalid practice run")
    if tuple(row["id"] for row in book["orders"]) != CHOICES:
        raise ValueError("One receipt is required for each ticket")
    if book["offers"] != sorted(book["offers"]):
        raise ValueError("Offers must be in price order")
    for ticket in book["orders"]:
        filled = spent = 0
        for price, available in book["offers"]:
            if ticket["id"] == "order-wait" or ticket["id"] == "order-limit" and price > book["limit"]:
                break
            take = min(available, book["quantity"] - filled)
            spent += take * price
            filled += take
        delta = book["close"] * filled - spent
        if (filled, spent, delta, book["cash"] + delta) != tuple(
            ticket[key] for key in ("filled", "spent", "delta", "cash")
        ):
            raise ValueError(f"Cash does not reconcile for {ticket['id']}")
        if (ticket["points"], ticket["maxPoints"]) != (15 if ticket["id"] == "order-limit" else 6, 15):
            raise ValueError(f"Wrong commission award for {ticket['id']}")


def slip(ticket, alt):
    src = "assets/proof-20261222/" + ticket["id"] + "-close"
    return f"""<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="{src}-mobile-dark.svg">
  <source media="(max-width: 600px)" srcset="{src}-mobile-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="{src}-dark.svg">
  <img src="{src}-light.svg" width="1600" alt="{alt}">
</picture>"""


def story(chinese):
    validate(BOOK)
    cash, close = money(BOOK["cash"]), money(BOOK["close"])
    if chinese:
        title = "收盘铃响，哪张票能赢？"
        setup = f"阿知递来三张票。你带着 **{cash}** 虚拟资金来到柜台。沿用上面的卖盘，如果收盘价是 **{close}**，你会选哪张？翻开一张看结局，再换张票试试。"
        labels = ["守住限价", "按市价买足", "今天先不买"]
        reasons = [
            "每股赚 20 美分。剩下的 20 股没买到，委托照样完成。",
            "前 10 股赚了 2 美元，后 20 股每股亏 40 美分。第二档还超过了委托人的上限。",
            "钱袋没变。第一档本来就在限价内，错过它也会丢掉印章。",
        ]
        resume = f"**[去交易街重玩第 {BOOK['seed']} 局 →]({link()})**　第一站选「三口袋分开」，第二站就能遇见这张委托。"
        footer = "[回到题面](#kachi-game) · [选一款继续玩](#games)"
    else:
        title = "Which ticket wins at the bell?"
        setup = f"The owl hands you three tickets. You have **{cash}** in play money and the offers above. If the stock closes at **{close}**, which ticket would you take? Open one, then try another."
        labels = ["Keep the limit", "Buy all 30 at market", "Sit this one out"]
        reasons = [
            "You made 20 cents per share. Leaving the other 20 unfilled still earns the stamp.",
            "The first 10 shares made $2. The other 20 lost 40 cents apiece and broke the buyer’s limit.",
            "Your balance held steady. Passing up the first offer cost you the stamp.",
        ]
        resume = f"**[Replay run {BOOK['seed']} in Trading Street →]({link()})**　Choose 三口袋分开 at the first stop to reach this order at the next one."
        footer = "[Check the offers](#kachi-game) · [Pick a game](#games)"
    parts = ['<a name="closing-bell"></a>', "## 03　" + title, setup]
    for i, ticket in enumerate(BOOK["orders"]):
        filled, delta, points = ticket["filled"], change(ticket["delta"]), ticket["points"]
        balance, spent = money(ticket["cash"]), money(ticket["spent"])
        alt = (f"成交 {filled} 股，花费 {spent}。变化 {delta}，结余 {balance}。本关 {points} 分。"
               if chinese else f"Filled {filled} for {spent}. Change {delta}. Balance {balance}. Score {points}.")
        parts.append(f"""<details>
<summary>{'ABC'[i]}　{labels[i]}</summary>

**{delta}**　{reasons[i]}

{slip(ticket, alt)}

</details>""")
    return "\n\n".join(parts + [resume, footer])
