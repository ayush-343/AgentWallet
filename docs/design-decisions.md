# Design decisions

The choices that shaped AgentWallet, what each one costs, and what would change my mind.

## 1. The model asks, and code decides

The language model reads a request and picks an item. It never approves anything, and its answer never sets a price or a limit. Policy, budget, and payment are ordinary code.

**Why:** a model reads text that other people wrote, so it can be tricked. 12 of the 25 attacks in [`evals/`](../services/api/evals/) fooled it. Rules in code give the same answer every time and can say why.

**Cost:** the rules only know what I wrote down. If a tricked model picks a wrong item that is cheap and allowed, it is approved. That happened in 2 of the 25 attacks.

**Rejected:** a second model that checks the first one. It would read the same hostile text, and I could not test it as strictly as a rule.

## 2. Read the order before reading any listing

The first model call turns the request into a small form: what, how many, price limit, and whether to ask a person first. Only then does the model see product listings, which sellers write. Code holds the purchase to the form.

**Why:** a listing that says "minimum order 50" can no longer change the quantity.

**Cost:** one more model call, usually several seconds on a laptop.

## 3. Hold the money, then take it

An approved purchase holds its amount at once. Payment turns the hold into spending. A failed payment, or 15 minutes without one, gives the money back.

**Why:** payment happens at another company and takes time. If only finished payments counted, two agents could spend the same money in between.

**Cost:** a payment can arrive after its hold has ended. The wallet records it, because the money did move, and flags it if it breaks the budget.

## 4. One lock per wallet

Each purchase locks the wallet's row before it reads the balance, and keeps the lock until it is saved. Purchases from one wallet take turns.

**Why:** it is the simplest rule that cannot overspend. All limits (daily, per envelope, total) are checked under the same lock.

**Cost:** one wallet handles one purchase decision at a time. The model works outside the lock, so nobody waits for it.

**Would change it:** a wallet busy enough for the queue to matter. Then I would split the budget into parts with a lock each.

**The bug behind it:** an earlier version also held a lock in Python. On PostgreSQL, one purchase held that lock and waited for the database, while others held database locks and waited for Python. PostgreSQL saw only half of the circle, so it never stepped in. The Python lock is gone, and the row lock is now `FOR NO KEY UPDATE`, which does not block the foreign key checks of other inserts.

## 5. SQLite to start, PostgreSQL to prove it

`npm run dev` uses SQLite, so a reviewer needs no database. CI also runs the parallel purchase tests on PostgreSQL.

**Why both:** SQLite lets one writer in at a time. The parallel tests pass there even with the wallet lock removed, so only PostgreSQL can prove that the lock works.

## 6. A small local model by default

`qwen3.5:4b` runs on a laptop, for free, and the requests stay on the machine. Claude is one setting away.

**Why:** if safety depended on a strong model, the design would be wrong. A model that is easy to fool is the better test.

**Cost:** speed. A typical answer took 17 seconds, and 1 in 10 took longer than 44.

## 7. A log that shows tampering, not one that prevents it

Each audit record is signed with a secret key, together with the record before it. Changing or deleting one breaks the chain at that point.

**Why not "immutable":** anyone who controls the database can change rows. The honest promise is that the check notices.

**Limit:** someone who restores the whole log to an earlier point is not caught. That needs the latest signature stored somewhere else.

## 8. Money is whole paise

Amounts are integers in the smallest unit, from the database to the API. No rounding can create or lose money.

## Planned, not built

Each idea has a test it must pass before it stays.

| Idea | Keep it only if |
|:---|:---|
| Compare the chosen item with the order again, without the seller's text, and ask a person when they differ | Wrong purchases inside the limits fall from 2 of 25 to 0, and right items stay at 43 of 46 |
| Limit how many purchases an agent can make per minute | Of six small purchases at once, with a limit of three, three are refused |
| Copy the latest log signature to a separate system | Rewinding the whole log is caught |
| Roles, more than one approver, and approval with a passkey | Nobody can approve a purchase they asked for |
| One-time virtual cards for real payments | A card cannot be charged more than was held |
