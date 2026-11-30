# Document Register

A place to keep a document and decide who may open it. One record holds a title, as
many files as you like, and an optional list of the people allowed to see it.

**Where:** **Documents → Document Register** in the CGM Shipping sidebar.

**Who:** System Manager and Documentation. A site can widen or narrow that on the
doctype itself, and a deploy will not undo the change.

---

## Keeping a document

1. **New**, then give it a **Title**. That is the only field you must fill.
2. Pick a **Document Type** if one fits. It is optional, and it is what ties a kept
   document to the types the shipment tasks ask for.
3. Add your files in the **Files** table, one row per file, with a short note in
   **What it is**. Who uploaded each file and when is stamped for you.
4. **Save**.

**Files are public.** They are served from `/files/`, which the web server hands out
without checking anything: not the access list below, not roles, not even a login.
Anyone holding a file's address can open it, as can anyone they forward it to. Read
the last section before putting something sensitive here.

---

## Who can open it

The **Access** tab decides, and it works the way a role's user list does.

| Access tab | Who can open the document |
|------------|---------------------------|
| **Empty** | Everyone who can use the Document Register |
| **Names someone** | Only the people named, plus whoever created it |

So a document is open until you narrow it. There is nothing to switch on, and no
way to leave it half set: **Add User** takes effect at once, without saving the
form.

**Can edit** decides what a named person may do. Left off, they can read the record
and download its files and nothing else. Ticked, they can change the record and add
files to it.

Three things worth knowing:

- **You keep your own document.** The person who created a record can always open
  it, and never needs to add themselves. A row naming them is dropped on save.
- **Only the creator, or a System Manager, can change the list.** Someone you gave
  **Can edit** to can work on the document but cannot hand it to anyone else.
- **A narrowed document leaves other people's lists.** It does not sit there
  refusing to open.

---

## Validity dates

**Validity** is a collapsed section holding **Starts** and **Expires**. Both are
optional, and the section opens by itself once either is filled, so a date you did
enter is never hidden behind a closed heading.

Nothing watches these dates yet. They are there to be read by a person, and they
are named to match [Licence Register](licences.md) so the reminder engine that
already chases licence expiry can be pointed at them when that is wanted.

---

## What it does not do

- **No expiry reminders.** Deliberate, for now. See above.
- **It is not visible to clients.** This is an internal store. The customer portal
  at `/documents` shows a shipment's own documents, which is a different thing. See
  [Portals](portals.md).
- **It is not the shipment's documents table.** A shipment's required documents are
  gathered by its document checkpoint tasks and live on the project. See
  [Operations](operations.md).
- **A System Manager can open everything.** `if_owner` and named-user rules are
  skipped for a role that grants plain read, which System Manager does, and that
  role can read the database directly in any case. "Only these people" means
  private from colleagues, not private from whoever administers the system. A
  document that must not be visible to IT does not belong in the ERP.
- **Naming people hides the record, not its files.** This is the one to know. The
  access list is enforced on the Document Register record: a document you are not
  named on disappears from your list and refuses to open. The files attached to it
  are public, so anyone who has a file's address can still download it, whether or
  not they are on the list, and whether or not they are logged in.

  That was a deliberate choice, so uploads behave the same way everywhere. The effect
  is that the access list is about tidiness and discretion rather than secrecy: it
  stops colleagues browsing documents that are not theirs, and it does not stop
  someone who has been sent a link. Anything that must genuinely be unreadable needs
  private attachments, which is a change to this doctype and a change to one test.

---

## Related guides

- [Licence & Permit Register](licences.md) - company licences, with expiry reminders
- [Document Trail](document-trail.md) - who did what to a document
- [Operations](operations.md) - the documents a shipment itself requires
