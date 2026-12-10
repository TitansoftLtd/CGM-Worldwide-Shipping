# Roles & Access

Who can open which document is decided in three separate places, and all three
have to line up. Most access complaints come from expecting one of them to be
enough. This guide explains the model, lists every role and profile in use, and
gives you a method for diagnosing "I cannot see it" reports.

**Where:** **Role Permissions Manager** (`/app/permission-manager`), the **User**
list, **Role Profile**, and **User Permission**.

**Who:** System Manager. Some of it needs the Administrator login, which is
covered in [Administration & Continuity](administration.md).

---

## At a glance

| Layer | Where it lives | What it does on its own |
|-------|----------------|-------------------------|
| [Role Profile](#role-profiles) | User form | Bundles roles onto a person. **Nothing.** |
| [Role](#the-roles) | Role list | A label. **Nothing.** |
| [Permission rule](#permission-rules) | Role Permissions Manager | Grants the access. **This is the only layer that grants anything.** |
| [User Permission](#user-permissions) | User Permission list | Silently narrows which *records* a person sees |
| [Own records only](#own-records-only) | Role Permissions Manager | Silently narrows access to records the person created |

There is no seniority in this system. A manager holding thirty roles still cannot
open a document unless one of those thirty roles has a permission rule for that
exact document. This is the single most common misunderstanding.

---

## The three layers

### Role profiles

A role profile is a named bundle of roles, set on the **Role Profiles** field of
the User form. It exists so you do not tick twenty roles by hand for each new
joiner.

Two things to know:

A profile grants nothing by itself. It only puts roles onto the person.

**Assigning a profile strips any role not in that profile.** Frappe rebuilds the
person's role list from the union of their profiles on every save. If someone
needs a role outside their profile, either add it to the profile or give them a
second profile that contains it. Adding the role by hand will work until the next
time the User record is saved, then it disappears. This has bitten us before.

### The roles

A role is only a label. It carries access solely through the permission rules
written against it.

### Permission rules

This is where access actually comes from. Each rule is a row of
role plus document plus the boxes read, write, create, delete, submit, cancel,
amend.

Open **Role Permissions Manager**, pick a document type, and you see every rule
on it. If a role has no row there, it grants nothing on that document, however
senior the person holding it. When somebody says "the role is not even listed",
that is not a fault, that is the answer.

> Permission rules are configuration, not code. Change them in the instance, never
> in the app. The app ships no role and no permission fixture on purpose, so that
> what production holds is never overwritten by a deployment. See the comment above
> `fixtures` in `hooks.py`.

---

## User permissions

A separate list that restricts a person to records *linked to a value*, most often
their own Employee record or a Company. It applies on top of the role rules and it
is invisible: the person sees a shorter list with no explanation.

If somebody can open a document type but a specific record is missing from their
list, check **User Permission** before you touch anything else.

---

## Own records only

A permission rule can carry the **Only If Creator** flag. The role then grants
access only to records that person created.

The flag is ignored if the person holds any other role granting the same right
without it. So the flag only bites people whose *only* route to the document
carries it. That is why the symptom is usually one or two staff on a single
profile, not a whole department.

---

## Role profiles in use

As at 1 December 2026. The role count is how many roles the profile bundles, not a
measure of power.

| Profile | People | Roles | For |
|---------|-------:|------:|-----|
| Staff Self Service | 15 | 2 | Everyone with no operational duties. Leave, expenses, timesheets, payslips. |
| Field Operations Officer | 8 | 7 | Field officers working allocations and verifications |
| Declarant | 3 | 4 | Customs declaration staff |
| Assistant Finance Manager | 2 | 13 | Finance, below CFO |
| Field Supervisor & Logistics Manager | 2 | 12 | Supervises field officers and transport |
| IT Support | 2 | 7 | ICT, day to day |
| Operations Administration Executive | 2 | 10 | Ops admin |
| Operations Supervisor | 2 | 6 | Supervises an ops team |
| Leave Approver | 2 | 1 | Add-on, approves leave. Pair with another profile. |
| Finance Alerts | 2 | 1 | Add-on, notification targeting only. Grants no access. |
| Accounts | 1 | 5 | Accounts assistant |
| Chairman | 1 | 26 | Chairman |
| Chief Financial Officer (CFO) | 1 | 27 | CFO |
| Director | 1 | 26 | Director |
| Documentation Coordinator | 1 | 18 | Coordinates documentation |
| Finance User | 1 | 8 | Finance, entry level |
| HR | 1 | 7 | HR |
| Head of operations | 1 | 7 | Head of ops |
| ICT Executive | 1 | 7 | ICT lead |
| Operations Manager | 1 | 10 | Ops manager |
| Operations Officer - Tracking & Transport | 1 | 6 | Container tracking and transport |
| Marketing Manager | 1 | 1 | Add-on for marketing |
| Quality Assurance and Projects coordinator | 1 | 30 | QA and projects. Very broad, close to System Manager. |

**Profiles nobody uses.** `Customer`, `Customs Declarant`,
`Digital Marketing Executive`, `Freight Quotation Executive`,
`Group HR & Administration Manager`, `Inventory`, `Manufacturing`,
`Office Administration Executive`, `Purchase`,
`Quality Assurance & Projects Coordinator`, `Sales`.

Leave them unless you are tidying deliberately. Two are worth noticing:
`Quality Assurance & Projects Coordinator` is a near duplicate of the one in use,
differing only in `&` and capitals, and `Customs Declarant` duplicates `Declarant`.
Deleting a profile does not remove roles already granted through it.

---

## The roles

### CGM roles, operations

| Role | Covers |
|------|--------|
| `Documentation` | Documentation team. Broad reach across shipment documents and the Document Register. |
| `Field Operations Officers` | Field officers. Allocations, verifications, container and seal records. |
| `Declarant` | Customs declaration. Several of its rules carry **Only If Creator**. |
| `Transport Officer` | Transport and container movement |
| `Tracking Officer` | Container tracking |
| `Operations Manager` | Ops management across projects and tasks |
| `Operations Admin Executive` | Ops administration |
| `Office Administration Executive` | Office admin, includes the Licence Register |
| `Documentation Coordinator` | Coordinates documentation |
| `Senior Supervisor`, `Senior Operations Manager` | Narrow approval roles |
| `Funding Approver` | Approves Funding Requests |

### CGM roles, licences

| Role | Covers |
|------|--------|
| `License Manager` | Maintains the Licence & Permit Register |
| `License User` | Reads the Licence Register |

See [Licence & Permit Register](licences.md).

### CGM roles, other

| Role | Covers |
|------|--------|
| `ICT user` | ICT, narrow |
| `Director` | Narrow. Director reach comes from the profile's other 25 roles, not this role. |
| `Marketing Manager` | Marketing |
| `quality assurance and projects coordinator` | Very broad. Note the lower case: this is the real role, and there is also an unused `chairman` in lower case. Watch the capitals when granting. |

### Roles that grant nothing

`Analytics`, `Finance Alerts`, `Opportunity Approver`, `CGM HR`.

These have no permission rules anywhere, so they confer no access. The first two
exist to target notifications, which is legitimate. `Opportunity Approver` and
`CGM HR` look like oversights and should be confirmed or removed. A role granting
nothing is not a bug by itself, but it does mislead anyone reading a user's role
list.

### Standard ERPNext and Frappe roles

Owned by ERPNext and HRMS, not by us. Grant them as they come and do not edit
their rules without a reason you can write down.

`Employee` and `Employee Self Service` back the self service profile.
`Accounts User`, `Accounts Manager`, `Finance User`, `Finance Manager` cover
finance. `Sales User`, `Sales Manager`, `Sales Master Manager` cover sales.
`Purchase User`, `Purchase Manager`, `Purchase Master Manager` cover buying.
`Stock User`, `Stock Manager`, `Item Manager` cover items and stock.
`HR Manager`, `HR User`, `Leave Approver`, `Expense Approver` cover HR.
`Projects User`, `Projects Manager` cover projects. `Auditor` is read only.
`Transporter` and `Customer` are portal roles, not desk roles.

`System Manager` is the administrative role and is covered in
[Administration & Continuity](administration.md).

### Automatic roles

`All`, `Guest` and `Desk User` are attached by Frappe, never by you. `All` covers
every logged in account including portal users. **`Desk User` covers every
internal staff account and only those**, which makes it the right role for
"everybody in the office", as used for wiki access.

These four, with `Administrator`, are hidden from Role Permissions Manager for
anyone who is not logged in as Administrator. See
[Administration & Continuity](administration.md).

---

## Diagnosing "I cannot see it"

Work in this order. Stopping at the first match saves a lot of time.

**1. Is the document type missing from their search entirely?**
Then they have no read rule for it. Open Role Permissions Manager for that
document and check whether any role they hold appears. This is the common case.

**2. Can they open the list, but a record is missing?**
Then it is a record level filter, not a role. Check **User Permission** for that
person, then check whether their granting rule carries **Only If Creator**.

**3. Do they get a clear "No permission" message?**
That only happens on a direct link to a record. The message is accurate: they have
no read on it.

**4. Did it work yesterday?**
Check whether the User record was saved recently. A role added by hand outside
their profile is removed on save. See [Role profiles](#role-profiles).

Frappe deliberately hides inaccessible document types from search rather than
listing them with an error, which is why the experience feels silent. That is
framework behaviour and not a setting on this project.

### The report for checking

**User Doctype Permissions** (search it in the awesome bar) answers both
directions:

Pick a **person** and it lists every document they can reach and what they can do
to each. This is the complete and reliable view.

Pick a **document** and it lists who can reach it. Use this one with care: it
leaves out access granted through the automatic roles, so a document opened up to
`Desk User` or `All` will under-report. When the answer matters, use the person
view.

---

## Granting access properly

Grant on the **role**, once, in Role Permissions Manager. Never per person.

Adding a rule for one individual means the next person in that job does not get
it, and nobody can tell from their profile why they differ. If a job needs access
that its role does not have, the role is what should change.

Before granting, decide separately whether the job needs to **see** it or to
**change** it. Those are different boxes and the second is the one worth arguing
about. Viewing can be generous. Creating, editing, deleting and approving should
be tight.

---

## Related

- [Administration & Continuity](administration.md), what only the Administrator can do, and what happens when the administrator leaves
- [CGM Shipping Settings](settings.md), the **Roles** tab, which is a separate app level mapping of which department owns which task and document action
- [Document Register](document-register.md), which has its own named user access control on top of roles
