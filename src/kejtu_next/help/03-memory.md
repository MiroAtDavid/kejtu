# Conversations and memory

## History, notes and People have different roles

Conversation history retains messages. With access, Kejtu can search prior
conversations and read exact source text. A model request has a finite context;
all saved messages are not automatically included in every reply. Search results
and automatic recall may contain only a selection. Kejtu should read relevant
originals before making specific claims about what was said.

To find a picture, mention the conversation, date or words you sent with it.
Search uses the text around the attachment. It cannot search for objects or
words visible only inside a picture. Kejtu can show a saved attachment without
sending it back to the model. To inspect its contents, a model with image
input needs to receive the picture. An online model receives it over the
network. If access to the original message is removed, an earlier reply
may no longer be able to display that attachment.

The notebook holds separately authored, versioned notes. Kejtu may save useful
continuity when note writing is allowed; a note is not necessarily a verbatim
message or an independently verified fact. Open **Settings → This conversation** to inspect current notes, revisions and available origins. The message
menu's **Save a memory…** lets you write a note linked to that question.
The historical notebook collection appears only when older imported notes are
available. A fresh installation has no old notebook entry.

People stores structured information about people and relationships with source
links. **Privacy & access** controls its conversational access. Being able to
remember a name does not grant access to email, contacts or somebody else's files.

## Your controls

**Settings → Privacy & access** contains People, reminder,
task and preference-recall choices. Notes and conversation controls share the **This conversation** page. A permission setting and a record's existence are separate: turning
access off does not delete the record. Existing conversations and per-source
access still matter. Kejtu should not infer that it has unrestricted memory.

## How preferences work

With note writing enabled, Kejtu can save a preference you state once. For
example, “I prefer brief answers” can apply beyond this chat. “Keep it short
today” should apply only now. Your current request takes priority.

Kejtu can also notice repeated choices, such as asking to see the diff first
in code reviews. An **observed pattern** needs two user messages in the same
workspace context, 1 to 90 days apart. The model decides whether they show
the same habit. It can miss or misread a pattern. Automatic recall stops
90 days after the latest supporting choice. The note stays in the notebook.
Preferences you state have no expiry.

In **Settings → Privacy & access → Preference recall**, open **Always
preferences**. Select a title to read the full text. Check the general
preferences you want to use and choose **Save preference recall**.
Chats with memory receive those exact notes starting with your next message,
even on a short reply like “go ahead”. Only you can select them. You have
300 words and 6,144 bytes in total, with up to 1,024 bytes per note.
Editing a selected note clears its selection. Check it again to approve the
new version.

Uncheck a preference and save to keep the note available for relevant tasks.
To delete it from the notebook, choose **Delete**, review the note and confirm
**Remove whole note**. This removes all its retained revisions and cannot be undone.
Kejtu checks for retained copies before removal. If a copy blocks deletion,
you can still uncheck the preference and save.

Other preferences can surface when the activity matches. **Off** pauses
automatic use of both kinds. You can still ask Kejtu to search your notes.

## Exclude or delete an exchange

Open the **Message actions** menu beside a question:

- **Exclude from recall** keeps the visible transcript and excludes the exchange
  from future recall. Recorded dependent material may also be excluded.
- **Delete exchange** removes that question, its reply/partial reply and owned
  execution records from the active archive. It does not delete the whole thread.
  Later replies, independent notes and other records keep their own text,
  including quotations. References to removed originals become unavailable.

Deletion is a local user action; Kejtu has no chat tool for deleting messages.
The confirmation explains its scope. A failed or unconfirmed operation must not
be described as a successful deletion. Pending operations can be inspected and
reconciled without automatically repeating them.

Deleting a notebook note is a separate operation with its own preview and checks;
it may refuse when retained copies require a copy-handling decision. Exchange
deletion is not a promise to erase all mentions, backups, exported files, external
services or disk-level remnants. Review those separately if that is your goal.
