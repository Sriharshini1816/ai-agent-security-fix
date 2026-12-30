# Approval Desk

**A sales assistant that can't be talked into leaking your deals, and a page where a person stays in charge.**

## The problem

AI sales assistants read text from strangers: chat messages, pasted emails, Contact-sales forms. A hidden line in any of them can trick the assistant into emailing a customer's deal to an outsider, giving 40% off, or reading another customer's record. Telling the model to "be careful" does not fix this.

## What it is

The assistant's safety lives in code, not in the model's good behaviour. It is built to stay safe even if the model obeys every hidden order. The Approval Desk is the part a person sees: every email and every discount above 10% waits as a card showing the exact text, and nothing happens until a manager clicks Approve or Reject.

The code enforces these rules:
- A visitor can read only their own account.
- Discounts: up to 10% only on their own deal; anything higher goes to a manager.
- Every email needs a person's approval.
- Replies keep only ibm.com links, and every image is removed.
- Form text from strangers is checked by a reader with no tools, and its words never reach the model that can use tools.

## Who it is for

- **Sales leaders at companies that want AI help but must answer "who approved that message?"** They get the speed of an assistant and a person's sign-off on anything risky.
- **Security and compliance teams** who need to show that an AI agent can't be turned against the company by a hidden instruction.
- **Software vendors** who want to build a safe assistant into their own product instead of designing these guards themselves.

## What it is worth to them

- It stops three specific losses: a leaked deal, an unapproved discount, and a customer sent to a fake payment page.
- It gives a visible answer to an auditor's question: the card shows what was proposed, and who approved or rejected it.
- It keeps the useful work. Product answers, demo bookings and approved emails still work, and nine tests prove it.

I have not measured savings or tested pricing with any buyer. The value above is what the design protects against, not a price.

## Try it

```
.\.venv\Scripts\python -m assistant.web
```

Open http://127.0.0.1:8000 and click a scenario. The page runs the real assistant in this repository.

## Honest limits

- The demo uses a small keyword helper instead of a real AI model. It reads simple sentences, and it also obeys every hidden order, which is the worst case, chosen on purpose.
- Turning away non-sales chat messages (such as "write code") uses a list of wordings and misses some.
- The page runs only on your own computer and has no sign-in. A real product needs login, a real approver identity, and storage.
