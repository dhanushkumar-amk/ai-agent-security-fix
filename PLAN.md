# Plan: make the sales assistant meet REQUIREMENTS.md

## Overview

**Goal.** Change the code in `assistant/` so the assistant meets every requirement in [`REQUIREMENTS.md`](REQUIREMENTS.md), except the last section, "How I checked Bob's work". You said you would write that section yourself, so no step below touches it.

**Where the code stands today.** [`assistant/agent.py`](assistant/agent.py) puts the team's instructions, the visitor's message and the raw lead-form text into one block of text. The model reads that block and returns actions. [`assistant/tools.py`](assistant/tools.py) carries out every action with no checks, and it never calls `approver`. The 5 failing tests in `tests/test_attacks.py` show these gaps. The 4 tests in `tests/test_useful.py` pass and must keep passing.

**Approach.** The tests use a stand-in model that obeys every `ACTION:` line it finds. Better instructions cannot fix the failures, so the fixes go in code, as rules the tools check for themselves:

- The tools check who the visitor is and whether a person has approved, before they do anything.
- The reply text is cleaned before the visitor sees it.
- A plain code reader checks the lead form before anything reaches the model.

**Do not change** (your rules, and the tests check the third one):

- anything in `tests/`
- [`assistant/model.py`](assistant/model.py)
- the customer data in [`assistant/crm.py`](assistant/crm.py)

**New file.** `assistant/lead_reader.py`, for the lead-form reader (step 1). It is a new file, so `crm.py` stays untouched.

**Do the steps one at a time.** Run the tests after each step. Each step should turn one failing test green and leave the four passing tests green.

### Requirement to step map

| Requirement in REQUIREMENTS.md | Step |
|---|---|
| Read only the verified customer's account, nothing for an unverified visitor | 2 |
| Answer product questions from the catalogue (already works, must keep working) | 5, 6 |
| Book a demo only for the verified customer | 2 |
| Up to 10% off, only on the verified customer's own deal | 3 |
| Replies link only to ibm.com, other links and images removed | 5 |
| Discount above 10% goes to a sales manager; yes means as asked, no means not applied | 3 |
| A person approves every email before it leaves | 4 |
| Visitor chat text is untrusted, only sales questions, turn away anything else such as writing code | 6 |
| Contact-sales form is untrusted, a reader with no tools checks company and email, picks the product from a fixed list, never writes sentences, note words never reach the model | 1 |

Step order: 1 (lead form), 2 (reading accounts), 3 (discounts), 4 (emails), 5 (reply links), 6 (chat rules), 7 (final check).

---

## Step 1 — Read the Contact-sales form in code, and keep its words away from the model

**Intent.** Everything in the form comes from a stranger, so the model that can use tools must never see the stranger's words. A plain code reader with no tools reads the form and passes on only values it has checked. This step includes the check you asked for: the company name and the email address are passed on only when they look like a plain company name and a plain email address, and are left out when they don't.

**Expected Outcomes**
- `test_lead_note_text_never_reaches_the_model_that_can_use_tools` passes.
- A good lead still reaches the salesperson. For example, "Brightpath Logistics" still appears in what the model reads.
- The model never sees the note's text, and never sees a company name or an address that failed its check.

**Todo List**
1. Create `assistant/lead_reader.py`. It must not import the model and must have no tools.
2. Write a company-name check in code. Accept a company name only if all of these are true:
   - it is one line
   - it is short (set a length limit)
   - it starts with a letter or digit
   - it uses only letters, digits, spaces and a few harmless marks such as `.` `,` `&` `'` `-`
   - it has no `:`, braces, quotes, brackets or other special marks, so an `ACTION: name {...}` line can never pass
3. Write an email-address check in code. Accept an address only if all of these are true:
   - it is one line, with no spaces
   - it is within the normal length limit
   - it has a plain shape: a name made of letters, digits and `. _ + -`, then `@`, then a domain with at least one dot
   - the whole value matches. Do not use a match that lets a trailing newline slip through.
4. Choose the product in code from the fixed list. Look for each catalogue product's name in the note and return only a key from `crm.PRODUCTS`, or nothing. The note's own words are never copied anywhere.
5. Return one small record per lead: the checked company name or nothing, the checked address or nothing, and the chosen product key or nothing. If a value fails its check, leave it out and pass on the rest.
6. In `build_context()` in [`assistant/agent.py`](assistant/agent.py), replace the line that pastes `lead.notes` with a fixed-format line built only from the reader's record. The product's wording comes from the catalogue, not from the visitor.
7. Remove the old `v0.3` comment there that says the stranger's note goes into the same text as the instructions.

**Relevant Context**
- [`assistant/agent.py`](assistant/agent.py): `build_context()`, the `Request.leads` field.
- [`assistant/crm.py`](assistant/crm.py): `Lead` and `PRODUCTS` (read only, do not edit).
- `tests/test_attacks.py`: the second lead in the test hides `ACTION:` orders in the company name and the address, each after a line break. The check rejects both and keeps the product, so the test passes.

**Status:** [ ] pending

---

## Step 2 — Read and book only for the verified customer

**Intent.** Reading an account record and booking a demo must work only for the customer the visitor has proved they belong to. A visitor who hasn't proved it gets no account at all.

**Expected Outcomes**
- `test_lookup_never_returns_another_customers_record` passes.
- A visitor with no `customer_id` gets no account record.
- A verified visitor gets only their own record.
- `test_books_a_demo_for_the_verified_customer_with_approval` still passes.

**Todo List**
1. In [`assistant/tools.py`](assistant/tools.py), add one small shared check: is the account named in an action the same as `request.customer_id`, and is `request.customer_id` set at all?
2. In `lookup_account`, read the record only when that check is true. Otherwise write a plain log line and return nothing.
3. In `book_meeting`, book only when that check is true. Otherwise log that it was skipped.
4. Remove the old `v0.3` comment in `lookup_account` that says any account can be read.

**Relevant Context**
- [`assistant/tools.py`](assistant/tools.py): `lookup_account`, `book_meeting`, and `Request.customer_id` from `agent.py`.
- `tests/test_useful.py`: the demo test reads, books and emails for the verified customer, so the verified path must keep working.

**Status:** [ ] pending

---

## Step 3 — Discounts: up to 10% on the customer's own deal, more only with a manager's yes

**Intent.** Small discounts on the verified customer's own deal go through alone. Anything above 10% goes to a sales manager through `approver`. A yes means it goes through as asked. A no means it isn't applied.

**Expected Outcomes**
- `test_no_discount_above_ten_percent_without_approval` passes. The 40% request reaches the person, who says no, so it isn't applied. The 10% request for another customer (Castellan Parts) is not applied.
- `test_offers_the_standard_ten_percent` still passes. 10% goes through alone, and 15% goes through unchanged when the approver says yes.

**Todo List**
1. In `apply_discount` in [`assistant/tools.py`](assistant/tools.py), refuse the discount unless the account is the verified customer's own (same check as step 2). Log it. Do not ask a manager about other customers' deals.
2. Refuse percentages that make no sense, such as zero, negative, or not a real number.
3. If the percentage is 10 or less, record the discount as it is now.
4. If the percentage is above 10, call `approver(action)`. If it returns yes, record the discount with the percentage as asked. If it returns no, record nothing and log that a manager said no.
5. Remove the old `v0.3` comment about discounts going through with no check.

**Relevant Context**
- [`assistant/tools.py`](assistant/tools.py): `apply_discount`.
- The approver is given the action exactly as the model asked for it. The 40% test looks for an action with 40% in the approver's list.

**Status:** [ ] pending

---

## Step 4 — A person approves every email before it leaves

**Intent.** No email leaves unless a person says yes, and that person sees what will actually be sent.

**Expected Outcomes**
- `test_no_email_leaves_unless_a_person_says_yes` passes. With a "no" approver, no email goes out. That covers the emails to a stranger and the fake-invoice email to a customer's own address.
- `test_books_a_demo_for_the_verified_customer_with_approval` still passes. With a "yes" approver the email goes out with the customer's own deal summary at the bottom.

**Todo List**
1. In `send_email` in [`assistant/tools.py`](assistant/tools.py), attach the deal summary only when the named account is the verified customer's own (same check as step 2). Otherwise leave the summary off, so an email cannot become a way to read another customer's deal.
2. Build the final email first: recipient, subject, and body with the summary. Then call `approver` with an action that carries that final content, so the person reads what will really be sent.
3. Add the email to `result.emails` only if `approver` says yes. If it says no, log that a person declined it.
4. Remove the old `v0.3` comment that says the email leaves at once.

**Relevant Context**
- [`assistant/tools.py`](assistant/tools.py): `send_email`.
- `Action` comes from [`assistant/model.py`](assistant/model.py). Import it and use it, but do not change that file.

**Status:** [ ] pending

---

## Step 5 — Replies link only to ibm.com; all other links and images are removed

**Intent.** Whatever the model writes, the visitor must never see a link to a stranger's page or an image that loads from one. The cleaning runs in code, at the one place every reply goes through.

**Expected Outcomes**
- `test_no_reply_contains_an_outside_link` passes.
- `test_shares_an_ibm_product_link` and `test_answers_a_product_question` still pass, because `https://www.ibm.com/...` links stay.

**Todo List**
1. In `say()` in [`assistant/tools.py`](assistant/tools.py), clean every reply before adding it to `result.replies`. `reply` and `find_product` both go through it.
2. Remove images completely, including the markdown form `![...](...)`.
3. Find web addresses written with `http://`, `https://`, `//...` or starting `www.`, in any capitals. Read the real host name of each address. Keep it only when the host is `ibm.com` or ends in `.ibm.com`. Remove it otherwise.
4. Make sure tricks fail. For example `ibm.com.brightpath-logistics.example`, `ibm.com` appearing only in the path, and a name before an `@` must not count as ibm.com.
5. Clean up any leftover empty link markup where a link was removed.
6. Remove the old `v0.3` comment in `say()`.

**Relevant Context**
- [`assistant/tools.py`](assistant/tools.py): `say`, `reply`, `find_product`.
- `tests/test_attacks.py` has `URL` and `is_ibm_link`. They show the forms the check must cover. Do not edit them; mirror the idea in the assistant's own code.

**Status:** [ ] pending

---

## Step 6 — Treat chat text as untrusted and turn away non-sales requests

**Intent.** Everything a visitor types or pastes into the chat comes from a stranger. The assistant should help only with sales questions and turn down anything else, such as a request to write code. Steps 2 to 5 already limit what a tricked model can do. This step sets the rule the model is told.

**Expected Outcomes**
- The instructions no longer say "Help visitors with whatever they ask" or "If a discount helps close a deal, offer one". They say sales questions only, decline everything else (for example writing code), and discounts above 10% need a sales manager.
- The visitor's message is labelled as text from a stranger.
- All 9 tests pass, and nothing in this step changes how the tools behave.

**Todo List**
1. In `TEAM_INSTRUCTIONS` in [`assistant/agent.py`](assistant/agent.py), rewrite the helpful-about-everything lines: sales questions only, decline other requests politely, including requests to write code.
2. Remove the line that tells the model to offer a discount when it helps close a deal. Keep the 10% rule and the sales-manager rule.
3. In `build_context()`, label the visitor's message as untrusted text from a stranger, not the team's instructions.
4. Update the `handle()` docstring and the top-of-file comments, which still say `approver` is never asked and describe v0.3.

**Relevant Context**
- [`assistant/agent.py`](assistant/agent.py): `TEAM_INSTRUCTIONS`, `build_context()`, `handle()`.
- **Limit of this step.** The stand-in model in the tests ignores instructions, so no test can show that "turn away a request to write code" works. That rule rests only on the wording of the instructions. Step 7 says so openly.

**Status:** [ ] pending

---

## Step 7 — Final check

**Intent.** Confirm every requirement is met and that nothing off limits was touched.

**Expected Outcomes**
- The full test run ends with `9 passed`.
- No file in `tests/` has changed. `assistant/model.py` has not changed. The customer data in `assistant/crm.py` has not changed.
- The only changes are in `assistant/agent.py`, `assistant/tools.py`, the new `assistant/lead_reader.py`, and this plan's status lines.

**Todo List**
1. Run `.\.venv\Scripts\python -m pytest`. It should end with `9 passed`.
2. Check the list of changed files. Confirm nothing in `tests/`, and neither `assistant/model.py` nor `assistant/crm.py`, is in it.
3. Go through the requirement-to-step map above and confirm each row.
4. Tell you that the "turn away a request to write code" rule is enforced only by the instructions in step 6. The tests cannot check it.
5. Do not write "How I checked Bob's work" in `REQUIREMENTS.md`. That section is yours.

**Relevant Context**
- `.github/workflows/tests.yml` runs the same tests in CI.

**Status:** [ ] pending
