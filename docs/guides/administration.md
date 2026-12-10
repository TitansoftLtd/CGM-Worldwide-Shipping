# Administration & Continuity

Who holds the keys, what only the Administrator can do, and how CGM gets back in
if the person who administers the system is unavailable. Read this before giving
anybody System Manager, and read the [continuity checklist](#continuity-checklist)
before relying on one person.

**Where:** the **User** list, **Role Permissions Manager**, and the hosting
dashboard for the site.

**Who:** System Manager, and whoever at CGM is accountable for the system
continuing to work. That second person is not necessarily technical and should
not be the same person as the first.

---

## At a glance

| | System Manager | Administrator |
|---|---|---|
| Nature | A role you grant to a named person | A single built-in account |
| How many | As many as you like | Exactly one, always present |
| Create users, assign roles and profiles | Yes | Yes |
| Change permission rules for ordinary roles | Yes | Yes |
| Change permission rules for `All`, `Guest`, `Desk User` | **No** | Yes |
| Edit or delete a standard DocType | **No** | Yes |
| Delete Email Queue entries | **No** | Yes |
| Start or stop the scheduler | **No** | Yes |
| Can be disabled, deleted or renamed | Yes | **No** |

The row that surprises people is the third. A System Manager is not a complete
substitute for the Administrator.

---

## The two kinds of administrator

### System Manager

A role, granted to a named employee. It covers nearly all day to day
administration: users, roles, profiles, permission rules, settings, reports.

Grant it to people, and grant it to more than one person. It is the right answer
for an IT administrator.

### Administrator

A single account that Frappe creates with the site. It is special in ways that
matter:

It **cannot be deleted, disabled or renamed.** Frappe refuses, by name.

It **implicitly holds every role**, including roles created after it. You never
grant it anything.

It is **not tied to an employee**, so it does not leave when somebody leaves.

Treat it as the break glass key, not as a daily login. Day to day work should
happen under named System Manager accounts so the activity log records who did
what. The Administrator login records only "Administrator", which tells you
nothing in an audit.

---

## What only the Administrator can do

These are hard restrictions in the framework, not settings you can relax.

**Permission rules for the automatic roles.** `All`, `Guest`, `Desk User` and
`Administrator` are hidden from Role Permissions Manager unless you are logged in
as Administrator. Anything granted to "everybody in the office" through
`Desk User`, such as wiki access, can only be seen or changed from that login.
A System Manager cannot even view those rules, let alone undo them.

**Standard DocTypes.** Editing or deleting a document type that ships with
Frappe, ERPNext or HRMS. Custom document types are not restricted.

**Deleting Email Queue entries.** Clearing stuck or failed outgoing mail.

**The scheduler.** Pausing or resuming background jobs.

**Standard reports, pages and Administrator owned custom fields.**

The practical consequence: if nobody can log in as Administrator, the system keeps
running and staff keep working, but a specific set of repairs becomes impossible
until Administrator access is recovered.

---

## If the administrator leaves or is unavailable

Three independent ways back in. Make sure at least two of them are true for CGM at
any time.

### 1. Another System Manager

The cheapest protection. Any other System Manager can create users, reassign
roles and profiles, and fix ordinary permission rules, including restoring a
System Manager role to somebody else.

As at 1 December 2026 six accounts hold System Manager, so a single departure does
not lock CGM out of routine administration. Three of the six sit in ICT, which is a
concentration worth watching: if the holders are chosen by department rather than
by seniority, one team reorganisation can remove most of them at once.

### 2. The Administrator login

Covers everything in [the section above](#what-only-the-administrator-can-do)
that a System Manager cannot do. Only useful if somebody can actually supply the
password, which is a question about where that password is kept, not about the
system.

### 3. The hosting account

The last resort, and the only one that works when nobody has any working login at
all. The site runs on Frappe Cloud. Whoever is a member of the Frappe Cloud team
that owns the site can reach the site from that dashboard and recover
Administrator access without knowing any in-site password.

**This is the one that decides whether CGM can ever be locked out.** If the only
members of that hosting team work for the service provider, then "no support from
the service provider" and "no access to our own system" are the same sentence. If
CGM has its own member on that team, CGM can always recover, with or without
anybody else.

Confirm who is on that team, and that at least one of them is a CGM employee,
before treating any of the rest of this guide as sufficient.

---

## Continuity checklist

Review this when an administrator joins or leaves, and once a year otherwise.

**At least three System Managers**, and not all in one department. Pick people
whose jobs will not all change at the same time.

**At least one CGM employee on the hosting account** that owns the site. Verified,
not assumed. This is the item that actually prevents lock out.

**The Administrator password held by CGM**, in the company password manager or
sealed with a senior officer, not only with the IT administrator and not only with
the service provider.

**The Administrator password changed when an administrator leaves**, since a
shared credential follows people out of the door.

**Named accounts for daily work.** Nobody should administer the system by logging
in as Administrator, because the audit trail then records nothing useful.

**Someone non-technical who knows this document exists.** Continuity fails when
the only person who knows the recovery path is the person who is missing.

---

## Appointing an administrator

Give the person the **System Manager** role, through their role profile where one
fits. Do not give them the Administrator password as a matter of course: that is a
separate decision, and for most IT administrators the answer is no, because System
Manager covers the work and leaves the break glass key with CGM.

Walk them through [Roles & Access](roles-and-access.md) first. The three layer
model is the part that is not obvious, and an administrator who has not understood
it will grant access per person rather than per role, which is how a permission
set becomes impossible to reason about.

---

## When somebody leaves

**Disable the account, do not delete it.** Deleting breaks the link from documents
they created and submitted. Disabling stops the login and keeps the history.
Open the User record and untick **Enabled**.

**Reassign anything addressed to them.** Check open approvals, the **Roles** tab in
[CGM Shipping Settings](settings.md), which maps document actions to roles rather
than to people, and the notification recipient lists.

**If they were an administrator**, change the Administrator password, and confirm
the remaining System Manager count is still at least three.

**Leave their User Permissions alone** until the account is disabled and you have
checked nothing else depends on them.

---

## Related

- [Roles & Access](roles-and-access.md), the three layer model, every role and profile, and how to diagnose access complaints
- [CGM Shipping Settings](settings.md), app level configuration a System Manager owns
