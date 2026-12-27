<script lang="ts">
  import HostDevelopment from "./HostDevelopment.svelte";
  import {
    ChatMessages,
    type ChatNotice,
  } from "$lib/features/reminders/messages";
  import HomeReminders from "$lib/features/reminders/HomeReminders.svelte";
  import { HOME_REMINDERS_MUTED } from "$lib/features/reminders/home-attention";
  import type { ReminderAttention } from "$lib/api/wire.generated";
  let reminderAttention: ReminderAttention[] = [];
  let attentionMore = false;
  let attentionStatus = "";
  let chatMessages: ChatMessages | null = null;
  let chatNotices: ChatNotice[] = [];
  let unreadChats: string[] = [];
  let noticeStatus = "";
  let noticeActionPending = false;
  let noticeActionAbsent = false;
  let noticeActing = false;
  let moreNotices = false;
  function updateChatNotices() {
    if (!chatMessages) return;
    chatNotices = chatMessages.items;
    unreadChats = chatMessages.unread;
    reminderAttention = chatMessages.attention;
    attentionMore = chatMessages.attentionMore;
    attentionStatus = chatMessages.error;
    // Home is muted, so recovery failures (including an unreadable saved
    // journal with no parsed pending intent) must remain visible in chat.
    noticeStatus = chatMessages.recoveryStatus;
    noticeActionPending = !!chatMessages.journal.pending;
    noticeActionAbsent = chatMessages.journal.absent;
    noticeActing = chatMessages.acting;
    moreNotices = chatMessages.more;
  }
  $: chatMessages?.select(selected);
  async function noticeAction(
    item: ChatNotice,
    action: "present" | "later" | "dismiss",
  ) {
    await chatMessages?.act(item, action);
  }

  import {
    confirmReaderClose,
    hasReaderDrafts,
    readerDrafts,
  } from "../workspace/reader-drafts";
  import type { SkillSelection } from "$lib/api/wire.generated";
  let selectedSkill: SkillSelection | null = null;
  import { writable } from "svelte/store";
  import {
    DOCUMENT_ASSIST,
    documentAnswer,
    type DocumentAssistant,
    type DocumentOutcome,
  } from "$lib/features/workspace/document-assist";
  import {
    documentHistory,
    type DocumentHistory,
  } from "$lib/features/workspace/document-conversation";
  import type { DocumentDiscussion } from "$lib/features/workspace/document-discussion";
  import {
    MATERIAL_MARK,
    draftMarking,
    type MaterialMark,
  } from "$lib/features/workspace/material-mark";
  const documentDiscussion = writable<DocumentDiscussion | null>(null);
  let discussionConversation = "";
  let documentChatModule = "";
  $: if (
    ($documentDiscussion || documentChatModule) &&
    selected !== discussionConversation &&
    !documentEditing
  ) {
    documentDiscussion.set(null);
    documentChatModule = "";
    openDocumentModule = "";
  }
  function releaseDocumentDiscussion(sessionId?: string) {
    if (!sessionId || $documentDiscussion?.reference.session_id === sessionId)
      documentDiscussion.set(null);
  }
  const documentHistoryStore = writable<DocumentHistory>({
    conversationId: "",
    entries: [],
    canEarlier: false,
    loading: false,
  });
  let documentOutcomes: Record<string, DocumentOutcome> = {};
  const documentAvailable = writable(false);
  const documentPending = writable(false);
  let documentEditing = false;
  const documentProgressStore = writable<Stream | null>(null);
  // Reuse the current foreground stream owner; the editor starts no second
  // stream, model request or retry. Final saved bodies remain authoritative.
  $: documentProgressStore.set(
    documentEditing && !streamPaused ? stream : null,
  );
  setContext<DocumentAssistant>(DOCUMENT_ASSIST, {
    discussion: documentDiscussion,
    releaseDiscussion: releaseDocumentDiscussion,
    async discuss(discussion) {
      const same =
        $documentDiscussion?.reference.session_id ===
        discussion.reference.session_id;
      if (
        (!same && (navigationLocked || ownerBusy || documentEditing)) ||
        loading ||
        uncertain ||
        selectedConversation?.imported
      )
        throw new Error(
          "Finish the current action and open an editable conversation to discuss this document.",
        );
      discussionConversation = selected;
      documentDiscussion.set(discussion);
      documentChatModule = discussion.reference.course_id;
      openDocumentModule = discussion.reference.course_id;
      if (workspacePage !== "journal") await openWorkspace("journal");
      await tick();
      transcript?.focusComposer();
    },
    progress: documentProgressStore,
    history: documentHistoryStore,
    earlier,
    async more(turnId) {
      const conversation = selected;
      const turn = turns.find((t) => t.id === turnId);
      const ref = turn?.bodies.find(
        (r) => r.role === "answer" && r.state === "ready",
      );
      if (!ref) return;
      while (selected === conversation && !bodies[ref.body_id]?.complete) {
        const oldEnd = bodies[ref.body_id]?.end ?? 0;
        await loadBody(turnId, ref);
        if ((bodies[ref.body_id]?.end ?? 0) <= oldEnd) break;
      }
    },
    outcome(requestId, outcome) {
      documentOutcomes = { ...documentOutcomes, [requestId]: outcome };
    },
    available: documentAvailable,
    pending: documentPending,
    async resolve() {
      const page = workspacePage,
        course = workspaceCourse;
      await resolve();
      if (page !== "journal") await openWorkspace(page, course);
    },
    async ask(text, signal, onAccepted) {
      if (
        ownerBusy ||
        documentEditing ||
        !loaded ||
        selectedConversation?.imported
      )
        throw new Error(
          "Finish the current action before asking Kejtu to edit.",
        );
      if (signal.aborted)
        throw new Error("Stopped. Your document is unchanged.");
      documentEditing = true;
      try {
        const accepted = await send(text, true, onAccepted);
        // First document instructions may create a conversation even if later
        // admission is uncertain. Retain that context without resubmitting.
        discussionConversation = selected;
        if (!accepted)
          throw new Error(
            error ||
              "The request was not confirmed. Check the pending request before sending again.",
          );
        return await documentAnswer(accepted, signal);
      } finally {
        documentEditing = false;
      }
    },
  });
  $: documentHistoryStore.set({
    conversationId: selected,
    entries: documentHistory(turns, bodies, documentOutcomes),
    canEarlier: !!before,
    loading,
  });
  $: documentPending.set(uncertain);
  $: documentAvailable.set(
    state === "ready" &&
      loaded &&
      !ownerBusy &&
      !documentEditing &&
      !selectedConversation?.imported,
  );

  import {
    appendPage,
    savedBody,
    type Stream,
  } from "$lib/features/chat/stream";
  import { onMount, tick, setContext } from "svelte";
  import {
    createWorkspace,
    localDate,
    workspaceRequest,
    type View as WorkspacePage,
  } from "$lib/features/workspace/workspace";
  import type { StudyReference } from "$lib/features/chat/study-requests";
  import type { MaterialPage } from "$lib/features/workspace/material-reader";
  import ConversationProject from "$lib/features/workspace/ConversationProject.svelte";
  // A new conversation's project and optional module: kept here until its
  // creation is acknowledged or recovered, then the saved link is shown.
  let draftProject = "";
  let draftModule = "";
  import WorkspaceView from "$lib/features/workspace/WorkspaceView.svelte";
  import Icon from "$lib/design/Icon.svelte";
  import {
    OPEN_GALLERY,
    REPLY_IMAGE,
    type ReplyImageReader,
    type OpenGallery,
  } from "$lib/features/chat/images";
  import { linkedGallery } from "$lib/features/chat/linked-gallery";
  import type { ChatPane } from "$lib/features/workspace/document-tabs";
  import ChatFileViewer from "$lib/features/chat/ChatFileViewer.svelte";
  import {
    CHAT_FILE,
    OPEN_DESIGN,
    type OpenDesign,
    previewFile,
    type OpenChatFile,
    type FilePreview,
  } from "$lib/features/chat/file-links";
  import WorkspaceNotice from "$lib/features/workspace/WorkspaceNotice.svelte";
  let materialSidebar: HTMLDivElement;
  // The open module's documents in the sidebar on its project page.
  let projectFilesModule = "";
  let workspaceView: WorkspaceView;
  let fileView: { conversation: string; preview: FilePreview } | null = null;
  let fileVisit = 0;
  // An empty conversation id represents the unsent first draft.
  let previewConversation: string | null = null;
  $: if (
    previewConversation !== null &&
    (selected !== previewConversation || conversationModule)
  )
    previewConversation = null;
  $: standaloneOpen =
    workspacePage === "journal" && previewConversation !== null;
  function openChatPane(pane: ChatPane) {
    if (workspacePage !== "journal" || !workspaceView?.openChatPane(pane))
      return false;
    fileVisit++;
    if (conversationModule) openDocumentModule = conversationModule;
    else previewConversation = selected;
    return true;
  }
  setContext<OpenGallery>(OPEN_GALLERY, (gallery) =>
    openChatPane({ kind: "images", gallery }),
  );
  let hostChat = "",
    hostRevision = "";
  function hostChanged(id: string, revision: string) {
    hostChat = id;
    hostRevision = revision;
  }
  $: shellRevision =
    offerHost && hostChat === selected && !stoppingTurn ? hostRevision : "";
  function closeDocuments() {
    fileVisit++;
    openDocumentModule = "";
    previewConversation = null;
    releaseDocumentDiscussion();
    void tick().then(() => transcript?.focusComposer());
  }
  setContext<OpenDesign>(
    OPEN_DESIGN,
    (url) => offerBrowser && openChatPane({ kind: "browser", visit: { url } }),
  );
  setContext<OpenChatFile>(CHAT_FILE, async (path, group) => {
    const conversation = selected;
    if (!conversation)
      throw new Error("Open a conversation to view this file.");
    if (
      group?.includes(path) &&
      openChatPane({
        kind: "images",
        gallery: linkedGallery(conversation, path, group),
      })
    ) {
      fileView = null;
      return;
    }
    const visit = ++fileVisit;
    const current = () => visit === fileVisit && selected === conversation;
    let result = await previewFile(conversation, path, {
      prefer_module:
        !!conversationModule &&
        !ownerBusy &&
        !navigationLocked &&
        !selectedConversation?.imported &&
        !turns.some((turn) => turn.imported),
    });
    if (!current()) return;
    if (result.kind === "module") {
      if (
        result.module === conversationModule &&
        workspaceView?.openFile(result.module, result.relative, result.code)
      ) {
        fileView = null;
        return;
      }
      result = await previewFile(conversation, result.path, {
        version_id: result.version,
      });
      if (!current()) return;
      if (result.kind === "module")
        throw new Error("This file could not be opened.");
    }
    // Let the reader classify text, including logs with no familiar suffix.
    // Only the link identity belongs in the tab, never file contents.
    if (result.kind === "text") {
      const link = { conversation, path: result.path, version: result.version };
      if (workspacePage !== "journal" || !workspaceView?.openPreview(link))
        throw new Error(
          "The document pane is unavailable. Reopen the link in chat.",
        );
      if (conversationModule) openDocumentModule = conversationModule;
      else previewConversation = conversation;
      fileView = null;
      return;
    }
    fileView = { conversation, preview: result };
  });
  $: if (fileView && fileView.conversation !== selected) fileView = null;
  let conversationModuleContext = {
    conversationId: "",
    projectId: "",
    moduleId: "",
  };
  let openDocumentModule = "";
  let moduleDocumentCounts: Record<string, number> = {};
  let documentBounds:
    import("../workspace/document-dock").DocumentDockBounds | null = null;
  $: linkedModule =
    conversationModuleContext.conversationId === selected && $workspace.snapshot
      ? $workspace.snapshot.courses.find(
          (row) =>
            !row.cancelled &&
            row.id === conversationModuleContext.moduleId &&
            (row.data.semester_id || "") ===
              conversationModuleContext.projectId,
        )
      : undefined;
  $: fileModule = documentChatModule
    ? $workspace.snapshot?.courses.find(
        (row) => !row.cancelled && row.id === documentChatModule,
      )
    : linkedModule;
  $: conversationModule =
    workspacePage === "journal" ? fileModule?.id || "" : "";
  $: documentModule =
    conversationModule &&
    openDocumentModule === conversationModule &&
    (moduleDocumentCounts[conversationModule] || 0) > 0
      ? conversationModule
      : "";

  function openModuleChat(id: string) {
    const course = $workspace.snapshot?.courses.find(
      (row) => !row.cancelled && row.id === id,
    );
    if (!course || ownerBusy || navigationLocked) return false;
    // A file belongs to this visit. Opening it must not reassign a saved chat
    // or replace its composer draft. Imported history needs an editable chat.
    if (selectedConversation?.imported || turns.some((turn) => turn.imported)) {
      void createConversation(course.data.semester_id || "", id);
    } else {
      if (!selected && !draftProject && !draftModule && !draft.trim()) {
        draftProject = course.data.semester_id || "";
        draftModule = id;
      }
      void openWorkspace("journal");
    }
    if ($documentDiscussion?.reference.course_id !== id)
      releaseDocumentDiscussion();
    discussionConversation = selected;
    documentChatModule = id;
    openDocumentModule = id;
    return true;
  }
  let studySourceOpening = false;
  async function openStudySource(reference: StudyReference) {
    if (ownerBusy || studySourceOpening)
      throw new Error("Finish the current action before opening this source.");
    if (
      !$workspace.snapshot?.courses.some(
        (course) => course.id === reference.courseId && !course.cancelled,
      )
    )
      throw new Error(
        "This module is unavailable. Check Projects and its current access settings.",
      );
    const conversation = selected,
      openedGeneration = generation;
    studySourceOpening = true;
    try {
      // A displayed link carries no authority. Resolve the retained artifact through
      // the existing permission-checked owner before navigating; never open its path.
      const result = await workspaceRequest<MaterialPage>(
        "materials.snapshot",
        {
          course_id: reference.courseId,
          artifact_id: reference.artifactId,
          offset: 0,
          maximum: 16384,
        },
      );
      if (
        selected !== conversation ||
        generation !== openedGeneration ||
        ownerBusy
      )
        throw new Error(
          "The conversation changed. Open this source again when ready.",
        );
      const source = result.source;
      if (
        !source ||
        source.artifact_id !== reference.artifactId ||
        source.path !== reference.path ||
        source.page !== reference.page ||
        !/^[0-9a-f]{64}$/.test(source.sha256)
      )
        throw new Error("This source does not match the saved request.");
      if (openModuleChat(reference.courseId)) {
        await tick();
        workspaceView.openMaterial(reference.courseId, source);
      }
    } finally {
      studySourceOpening = false;
    }
  }
  import Tasks from "$lib/features/tasks/Tasks.svelte";
  import Research from "$lib/features/tasks/Research.svelte";
  import Home from "$lib/features/workspace/Home.svelte";
  import Welcome from "$lib/features/help/Welcome.svelte";
  import IntroductionLine from "$lib/features/help/IntroductionLine.svelte";
  import type { OnboardingStatus } from "$lib/api/wire.generated";
  let onboarding: OnboardingStatus | null = null;
  let onboardingBusy = false;
  let onboardingUncertain = false;
  let onboardingError = "";
  async function refreshOnboarding() {
    try {
      onboarding = await request("onboarding.read", {});
      onboardingUncertain = false;
      onboardingError = "";
    } catch (caught) {
      onboardingError =
        caught instanceof Error ? caught.message : String(caught);
    }
  }
  async function changeOnboarding(
    action: "start" | "complete" | "skip",
    conversationId: string | null = null,
  ) {
    if (!onboarding || onboardingBusy || onboardingUncertain) return false;
    onboardingBusy = true;
    onboardingError = "";
    try {
      onboarding = await request("onboarding.change", {
        action,
        conversation_id: conversationId,
        expected_revision: onboarding.revision,
      });
      return true;
    } catch (caught) {
      // A committed save may have lost its acknowledgement. Read back explicitly;
      // never replay a start or finish, or allow a send under unknown guidance.
      onboardingUncertain = true;
      onboardingError =
        caught instanceof Error ? caught.message : String(caught);
      return false;
    } finally {
      onboardingBusy = false;
    }
  }
  async function startIntroduction() {
    if (
      ownerBusy ||
      draft.trim() ||
      !onboarding ||
      onboarding.status !== "available"
    )
      return;
    await createConversation();
    sending = true;
    try {
      createKey ??= identity();
      const created = await request("conversation.create", {
        mutation_key: createKey,
      });
      selected = created.conversation_id;
      createKey = null;
      if (await changeOnboarding("start", selected)) {
        // Prepare, never send. The user's click on Send owns the model request.
        draft =
          "Help me get started with Kejtu. Let’s find one useful thing to do together.";
        await listConversations();
      }
    } catch (caught) {
      unconfirmed = "change";
      const refusal = answeredRefusal(caught);
      if (refusal !== null)
        await resolve(
          refusal.wait
            ? `${refusal.text} Try again in a moment.`
            : refusal.text,
        );
      else {
        uncertain = true;
        failure(caught);
      }
    } finally {
      sending = false;
    }
  }
  let showAppearance = 0;
  let showHelp = 0;
  function openHelp() {
    if (navigationLocked || loading) return;
    showHelp += 1;
    notebookOpen = false;
    inspectTurnId = "";
    showOperations();
  }
  let showModels = 0;
  let showPictures = 0;
  function openModels() {
    if (navigationLocked || loading) return;
    showModels += 1;
    notebookOpen = false;
    inspectTurnId = "";
    showOperations();
  }
  async function finishWelcome(then?: () => void) {
    if (ownerBusy) return;
    if (await changeOnboarding("complete")) then?.();
  }
  import StudyNav from "$lib/features/workspace/StudyNav.svelte";
  import type { Source } from "$lib/features/workspace/workspace";
  import {
    PREVIEW_CHAT,
    PREVIEW_REFRESH,
    previewImageAllowance,
    withPreviewImage,
    type ShowPreview,
  } from "$lib/features/workspace/html-preview";
  import "$lib/features/workspace/workspace.css";
  import {
    workspaceNavigationLocked,
    type ProjectTaskOrigin,
  } from "$lib/features/workspace/workspace";
  const workspace = createWorkspace();
  let workspacePage: WorkspacePage = "journal";
  let projectTaskOrigin: ProjectTaskOrigin | undefined;
  let workspaceCourse = "",
    personalTaskLock = false,
    tasksVisited = false,
    researchVisited = false,
    shelfVisited = false,
    showAccess = 0,
    personalTaskScope = "",
    taskScopeVisit = 0,
    taskListVisit = 0,
    projectListVisit = 0,
    projectScopeVisit = 0;
  let compactMargins =
    typeof window !== "undefined" && window.innerWidth <= 1000;
  let journalScroll = 0;
  let studyScroll = 0;
  let lastStudyPage: WorkspacePage = "semesters";
  let journalFocus: HTMLElement | null = null;
  let workspaceSurface: HTMLElement | undefined;
  async function openWorkspace(
    next: WorkspacePage,
    id = "",
    origin?: ProjectTaskOrigin,
  ) {
    const shelfShortcut =
      next === "shelf" && (id === "Skills" || id === "Connections");
    if (
      navigationLocked ||
      loading ||
      documentEditing ||
      (!shelfShortcut && (uncertain || sending))
    )
      return;
    // The main destinations share one lazily mounted controller each. Project
    // shortcuts set a list scope without replacing either task or chat drafts.
    if (next === "tasks") {
      projectTaskOrigin = origin;
      personalTaskScope = id;
      if (id) taskScopeVisit++;
      tasksVisited = true;
    }
    // Projects without a target is the list of projects (never the last
    // project or module left open); with one, that project or module again.
    if (next === "semesters") {
      if (id) projectScopeVisit++;
      else projectListVisit++;
    }
    if (next === "research") researchVisited = true;
    if (next === "shelf") {
      shelfVisited = true;
      shelfEntry =
        id === "Skills" || id === "Connections" ? { filter: id } : {};
    }
    if (next === "workspace-settings") {
      await openCalendarSettings();
      return;
    }
    if (next === workspacePage && (!id || id === workspaceCourse)) {
      view = "chat";
      indexOpen = false;
      return;
    }
    const returningToStudy =
      workspacePage === "journal" &&
      next === lastStudyPage &&
      (!id || id === workspaceCourse);
    if (
      workspacePage !== "journal" &&
      workspacePage !== "home" &&
      next === "journal"
    )
      studyScroll = scrollElement?.scrollTop || 0;
    if (workspacePage === "journal" && next !== "journal") {
      fileVisit++;
      transcript?.remember();
      journalScroll = scrollElement?.scrollTop || 0;
      const focused = document.activeElement;
      if (
        focused instanceof HTMLElement &&
        (focused === scrollElement || focused.closest(".kept-chat"))
      )
        journalFocus = focused;
    }
    workspacePage = next;
    if (next === "semesters") lastStudyPage = next;
    if (id && next === "semesters") workspaceCourse = id;
    view = "chat";
    indexOpen = false;
    await tick();
    if (scrollElement)
      scrollElement.scrollTop =
        next === "journal" ? journalScroll : returningToStudy ? studyScroll : 0;
    if (next === "journal") {
      if (journalFocus?.isConnected)
        journalFocus.focus({ preventScroll: true });
    } else if (next === "home") scrollElement?.focus({ preventScroll: true });
    else workspaceSurface?.focus({ preventScroll: true });
  }
  async function openCalendarSettings() {
    if (navigationLocked || loading || documentEditing || uncertain || sending)
      return;
    await openWorkspace("overview");
    workspaceView?.openCalendarSettings();
  }

  // A PDF mark lives in the draft as its "Marked passage" card: sending or
  // removing the card unmarks the page, and a new mark replaces the old card.
  const marking = draftMarking(
    () => draft,
    (value) => (draft = value),
    () => ownerBusy || sending || uncertain || documentEditing,
    () => releaseDocumentDiscussion(),
  );
  setContext<MaterialMark>(MATERIAL_MARK, marking.context);
  $: marking.sync(draft);
  setContext<ShowPreview>(PREVIEW_CHAT, async (capture) => {
    const available = () =>
      loaded &&
      !loading &&
      !navigationLocked &&
      !ownerBusy &&
      !sending &&
      !uncertain &&
      !documentEditing &&
      !selectedConversation?.imported &&
      !turns.some((turn) => turn.imported);
    if (!available())
      throw Error("Open an editable chat to share the preview.");
    const before = draft,
      conversation = selected,
      archive = stateId;
    const maximum = selected ? conversationMessageBytes : launchMessageBytes;
    const frame = await capture((path, quote) =>
      previewImageAllowance(before, path, maximum, quote),
    );
    if (
      !available() ||
      selected !== conversation ||
      stateId !== archive ||
      draft !== before
    )
      throw Error("The chat or draft changed. Try sharing again.");
    const next = withPreviewImage(
      draft,
      frame,
      selected ? conversationMessageBytes : launchMessageBytes,
    );
    releaseDocumentDiscussion();
    draft = next;
    await openWorkspace("journal");
    transcript?.focusComposer();
  });
  function discussMaterial(text: string) {
    if (ownerBusy) return;
    releaseDocumentDiscussion();
    draft = draft.trim() ? `${draft}\n\n${text}` : text;
    void openWorkspace("journal").then(() => transcript?.focusComposer());
  }

  import {
    identity,
    reconcilePending,
    recordRendered,
    presentWindow,
    relaunchAfterUpdate,
    request,
  } from "$lib/api/client";
  import { readChat } from "$lib/features/chat/read-chat";
  import "$lib/design/tokens.css";
  import "$lib/design/chat.css";
  import Notebook from "$lib/features/notebook/Notebook.svelte";
  import AppShell from "$lib/features/chat/AppShell.svelte";
  import {
    readBookmark,
    writeBookmark,
    type ReadingPosition,
  } from "$lib/features/chat/reading-position";
  import JournalIndex from "$lib/features/chat/JournalIndex.svelte";
  import Operations from "$lib/features/chat/Operations.svelte";
  import type { ShelfFilter } from "$lib/features/settings/shelf-library";
  import Packages from "$lib/features/settings/Packages.svelte";
  import Transcript from "$lib/features/chat/Transcript.svelte";
  import { visibleConversationLabel } from "$lib/features/chat/conversation-label";
  import { ActivityBridge } from "$lib/features/background/activity";
  import type {
    Arguments,
    BodyRef,
    Conversation,
    Inspection,
    Profile,
    Results,
    Turn,
    UpdateStatus,
  } from "$lib/api/wire.generated";
  let imageViewerOpen = false;

  import type {
    VisibleBody as Body,
    ImageReader,
  } from "$lib/features/chat/images";

  /**
   * Transport and state coordinator.
   *
   * Every native request, generation token, poll, lock and recovery path stays
   * here; the chat components are presentation only. Keeping request ownership
   * in one place is what lets the later stream assignment change how a reply is
   * drawn without moving transport.
   */
  let state: "loading" | "ready" | "unavailable" = "loading";
  let error = "";
  let notice = "";
  // The lines are hosted by the transcript, directly above its message field,
  // or by the foot of a page that has no field.
  $: hasLines =
    !!error ||
    !!notice ||
    (streamPaused && !!selected) ||
    !!activityError ||
    uncertain ||
    (!!onboardingError && onboarding?.status !== "available") ||
    (!!noticeStatus && workspacePage === "journal");
  let exchangeNotice = "";
  let exchangeNoticeTimer: ReturnType<typeof setTimeout>;
  function showExchangeNotice(message: string) {
    clearTimeout(exchangeNoticeTimer);
    exchangeNotice = message;
    exchangeNoticeTimer = setTimeout(() => (exchangeNotice = ""), 4000);
  }
  let identityLine = "";
  // Installed Linux only (hello says so): a package update of Kejtu itself.
  let installedUpdate: UpdateStatus | null = null;
  let relaunching = false;
  let relaunchError = "";
  let savePrompt = false;
  let capabilities = "";
  let offerHost = false;
  import Gallery from "../pictures/Gallery.svelte";
  import {
    PICTURE_CHAT,
    pictureChat,
    pictureArgument,
  } from "../pictures/chat-pictures";
  import {
    updated as pictureUpdate,
    message as pictureError,
  } from "../pictures/pictures";
  import { materialPortal } from "../workspace/material-portal";
  let offerPictures = false;
  let galleryEntry: { id: string } | null = null;
  let galleryDraft = false;
  const pictures = pictureChat(
    (id = "") => {
      if (offerPictures && openChatPane({ kind: "pictures" }))
        galleryEntry = { id };
    },
    () => {
      showPictures++;
      openModels();
    },
    () => void tick().then(() => transcript?.focusComposer()),
  );
  const {
    dock: galleryDock,
    available: pictureAvailable,
    choice: pictureChoice,
    viewer: pictureViewer,
  } = pictures;
  $: $pictureAvailable = offerPictures;
  $: if ($pictureUpdate && !$pictureUpdate.picture) {
    pictures.show($pictureUpdate.id, null);
    if ($pictureViewer?.id === $pictureUpdate.id) $pictureViewer = null;
    if (
      $pictureChoice &&
      $pictureChoice.action !== "create" &&
      $pictureChoice.item.id === $pictureUpdate.id
    )
      $pictureChoice = null;
  }
  $: if ($pictureUpdate?.picture) pictures.finished($pictureUpdate.picture);
  let requestedPicture = "";
  $: if (requestedPicture) {
    const row = turns.find((t) => t.id === requestedPicture);
    if (row && row.status !== "running") {
      if (row.status === "completed" && !row.picture_id)
        notice ||=
          "The chat model didn’t request a picture. You can enter instructions directly in + → Gallery.";
      requestedPicture = "";
    }
  }
  setContext(PICTURE_CHAT, pictures);
  let offerBrowser = false;
  let conversations: Conversation[] = [];
  let conversationCursor: string | null = null;
  let listing = false;
  let selected = "";
  let turns: Turn[] = [];
  const turnPageSize = 20;
  let before: string | null = null;
  let loading = false;
  let loaded = false;
  let generation = 0;
  let bodies: Record<string, Body> = {};
  let bodyLoading: Record<string, boolean> = {};
  let inspections: Record<
    string,
    { items: Inspection[]; next_cursor: string | null }
  > = {};
  let draft = "";
  let sending = false;
  let uncertain = false;
  /** What the pause is about, for its sentence and for what a check that finds
   * nothing may promise: a message from the field, a request from the document
   * chat (its text lives there), or any other change. */
  let unconfirmed: "message" | "document" | "change" = "message";
  let intent: Arguments["turn.submit"] | null = null;
  let createKey: string | null = null;
  let exchangeIntent: Arguments["exchange.action"] | null = null;
  let active: string | null = null;
  let stoppingTurn: string | null = null;
  $: if (stoppingTurn && stoppingTurn !== active) stoppingTurn = null;
  let stream: Stream | null = null;
  let streamingEnabled = false;
  let streamPaused = false;
  let statusAt = 0;
  let pollTimer: ReturnType<typeof setTimeout> | undefined;
  let destroyed = false;
  let polling = false;
  let notebookOpen = false;
  let notebookLock = false;
  let accessLock = false;
  let recoverAccess = false;
  let reminderLock = false;
  let peopleLock = false;
  let webLock = false;
  let recoverWeb = false;
  let modelsBusy = false;
  let shelfBusy = false;
  let shelfEntry: { filter?: ShelfFilter } = {};
  let showFiles = 0;
  /** Local layout preference; it never changes model or archive settings. */
  let quiet = false;
  let indexOpen = false;
  let scrollElement: HTMLElement | undefined;
  let transcript: Transcript | undefined;
  const readingPositions = new Map<string, ReadingPosition>();
  function rememberReading(id: string, position: ReadingPosition) {
    if (id === selected && loaded && !loading) {
      const anchor = turns.find((turn) => turn.id === position.anchorId);
      position.bodyEnds = Object.fromEntries(
        (anchor?.bodies ?? []).map((ref) => [
          ref.body_id,
          bodies[ref.body_id]?.end ?? 0,
        ]),
      );
      writeBookmark(stateId, { conversationId: id, position });
    }
  }
  function rememberBeforeClosing() {
    transcript?.remember();
  }
  function toggleQuiet() {
    transcript?.remember();
    quiet = !quiet;
    indexOpen = false;
    try {
      localStorage.setItem("kejtu-next:journal:quiet", String(quiet));
    } catch {
      /* Layout remains usable without browser storage. */
    }
  }
  $: otherEditorLocked =
    onboardingBusy ||
    onboardingUncertain ||
    notebookLock ||
    accessLock ||
    reminderLock ||
    peopleLock ||
    webLock ||
    modelsBusy ||
    researchLock ||
    backgroundLock ||
    personalTaskLock;
  // Shelf locks navigation and chat while it works, but must not treat its own
  // lock as competing work and cancel the setup it just started.
  $: editorLocked = otherEditorLocked || shelfBusy;
  $: otherControlsLocked =
    otherEditorLocked || $workspace.busy || !!$workspace.pending;
  $: controlsLocked = otherControlsLocked || shelfBusy;
  $: navigationLocked = editorLocked || workspaceNavigationLocked($workspace);
  let stateId = "";
  let firstTaskDue: string | null = null;
  let taskToday = localDate();
  let taskRead = 0;
  let nextTaskCheck = 0;
  async function refreshTaskDue(changed = false) {
    if (state !== "ready" || destroyed) return;
    taskToday = localDate();
    if (!changed && performance.now() < nextTaskCheck) return;
    const read = ++taskRead;
    nextTaskCheck = Infinity;
    try {
      const { due } = await request("task.next_due", {});
      if (read === taskRead && !destroyed) firstTaskDue = due;
    } catch {
      /* Keep the last confirmed date until the next read. */
    } finally {
      // Edits and returning to the app can supersede an older read immediately.
      if (read === taskRead) nextTaskCheck = performance.now() + 60_000;
    }
  }
  let researchNew = 0,
    researchLock = false,
    backgroundLock = false;
  import {
    unread,
    type ResearchTarget,
    type FindingView,
  } from "../tasks/research-view";
  let researchTarget: ResearchTarget | null = null;
  let researchVersion = 0;
  let researchReading = false;
  let researchRefreshRequested = false;
  let workspaceLastActive: string | null | undefined;
  const designRefresh = new Set<() => void>();
  setContext(PREVIEW_REFRESH, designRefresh);
  $: if (state === "ready" && active !== workspaceLastActive) {
    const finished = workspaceLastActive != null && active === null;
    if (
      finished &&
      turns.some(
        (turn) =>
          turn.id === workspaceLastActive && turn.status === "completed",
      )
    )
      designRefresh.forEach((refresh) => refresh());
    workspaceLastActive = active;
    if (finished) {
      void workspace.refresh().catch(failure);
      void refreshTaskDue(true);
      void refreshResearch(true);
    }
  }
  async function refreshResearch(invalidate = false) {
    if (state !== "ready" || destroyed) return;
    // Periodic polling must not invalidate a slow read over and over. Only an
    // observed change or returning to the app requires an immediate follow-up.
    if (researchReading && !invalidate) return;
    researchRefreshRequested = true;
    if (researchReading) return;
    researchReading = true;
    try {
      // A review can commit while an older read is in flight. Queue one fresh
      // read and discard that stale response instead of waiting for the timer.
      while (researchRefreshRequested && !destroyed) {
        researchRefreshRequested = false;
        try {
          const overview = await request("research.overview", { limit: 1 });
          if (destroyed || researchRefreshRequested) continue;
          researchNew = unread(overview.counts);
          // A run can change status without changing the unread count.
          researchVersion++;
        } catch {
          /* Keep the last known marker; Research shows explicit read errors. */
        }
      }
    } finally {
      researchReading = false;
    }
  }
  let observedComputerZone = new Intl.DateTimeFormat().resolvedOptions()
    .timeZone;
  let readingComputerZone = false;
  async function refreshComputerZone(onReturn = false) {
    const availability = $workspace.snapshot?.settings?.availability;
    if (
      availability?.timezone_mode !== "computer" ||
      readingComputerZone ||
      $workspace.busy ||
      $workspace.pending
    )
      return;
    const current = new Intl.DateTimeFormat().resolvedOptions().timeZone;
    if (!onReturn && current === observedComputerZone) return;
    readingComputerZone = true;
    try {
      await workspace.refresh();
      observedComputerZone = current;
    } catch (caught) {
      failure(caught);
    } finally {
      readingComputerZone = false;
    }
  }

  function refreshOnReturn() {
    schedulePoll();
    if (document.visibilityState === "visible") {
      void refreshComputerZone(true);
      void refreshTaskDue(true);
      void refreshResearch(true);
    }
  }
  function openResearch(jobId?: string, view?: FindingView) {
    if (navigationLocked || loading) return;
    researchTarget = { jobId, view, token: (researchTarget?.token ?? 0) + 1 };
    void openWorkspace("research");
  }
  function discussResearch(text: string) {
    if (ownerBusy) return;
    draft = draft.trim() ? `${draft}\n\n${text}` : text;
    showChat();
  }
  /** Research's "New research": a fresh conversation to describe the search. */
  async function newResearch() {
    if (ownerBusy || sending || uncertain || controlsLocked || active) return;
    if (documentEditing) return;
    await createConversation();
    discussResearch("Set up a new research search: ");
  }
  /** Settings and main destinations retain their mounted controllers. */
  let view: "chat" | "operations" = "chat";
  let inspectTurnId = "";
  let showInspection = 0;
  let launchMessageBytes: number | null = null;
  let conversationMessageBytes: number | null = null;
  let launchProfile: Profile | null = null;
  let activity: ActivityBridge | null = null;
  let activityError = "";

  // While a lock is set, the view that owns the pending change cannot be left:
  // ReminderAccess clears its own lock in onDestroy, so unmounting it mid-change
  // would silently unlock sending. The same holds for Notebook's removal lock.
  $: operationsOpen = view === "operations";
  $: shelfOwnerBusy =
    sending ||
    uncertain ||
    loading ||
    !!active ||
    otherControlsLocked ||
    documentEditing;
  $: ownerBusy = shelfOwnerBusy || shelfBusy;
  /** Saved metadata owns names; transcript reads never rename a conversation. */
  $: selectedConversation =
    conversations.find((item) => item.conversation_id === selected) ?? null;
  function toggleIndex() {
    transcript?.remember();
    if (compactMargins) indexOpen = !indexOpen;
    else toggleQuiet();
  }

  $: indexConversations = conversations.map((item) => ({
    id: item.conversation_id,
    label:
      item.title ??
      `${visibleConversationLabel(item.created_at)} · ${item.conversation_id.slice(0, 8)}`,
    createdAt: item.created_at,
  }));

  let titleTimer: ReturnType<typeof setTimeout> | undefined;
  function scheduleTitle(delay = 2500) {
    clearTimeout(titleTimer);
    if (!destroyed && selected) titleTimer = setTimeout(refreshTitle, delay);
  }
  async function refreshTitle() {
    const cid = selected,
      token = generation;
    if (destroyed || !cid) return;
    if (
      document.visibilityState !== "visible" ||
      draft.trim() ||
      ownerBusy ||
      view !== "chat"
    ) {
      scheduleTitle();
      return;
    }
    try {
      const result = await request("conversation.title", {
        conversation_id: cid,
      });
      if (destroyed || token !== generation || result.conversation_id !== cid)
        return;
      // Updating a name in place must never reorder rows or rebuild the page.
      conversations = conversations.map((item) =>
        item.conversation_id === cid ? { ...item, title: result.title } : item,
      );
      if (result.status === "waiting" || result.status === "running")
        scheduleTitle();
    } catch {
      // The durable first-question label remains usable when titling fails.
    }
  }
  $: inspection = inspectTurnId ? (inspections[inspectTurnId] ?? null) : null;
  $: activityContext = {
    conversation_id: selected || null,
    draft: draft.length > 0 || galleryDraft || $readerDrafts,
    dialog:
      imageViewerOpen ||
      operationsOpen ||
      !!$pictureViewer ||
      workspacePage === "research" ||
      workspacePage === "shelf" ||
      workspacePage === "tasks" ||
      controlsLocked ||
      sending ||
      uncertain ||
      loading ||
      state !== "ready",
  };
  $: if (activity && activityContext) activity.changed();

  function failure(caught: unknown) {
    // Refused during a package update: the bottom-right notice explains it.
    if ((caught as { code?: unknown } | null)?.code === "updating") {
      void refreshUpdate();
      return;
    }
    error = caught instanceof Error ? caught.message : String(caught);
  }

  /** The backend's own answer to a refused request, else null. It said no and
   * said why (busy with something else, no model yet, the message does not fit):
   * that is not a lost acknowledgement, so the caller asks the record at once
   * (`resolve`) instead of pausing; sending is released only by what that record
   * says. `wait` marks the refusals that only ask the person to try again.
   * A reply the window could not read and a refusal during a package update are
   * not answers in this sense: they pause as a lost acknowledgement does. */
  function answeredRefusal(
    caught: unknown,
  ): { text: string; wait: boolean } | null {
    // A refusal carries the backend's code (read the way `failure()` reads it);
    // a request that never got an answer fails without one.
    const code = (caught as { code?: unknown } | null)?.code;
    if (!(caught instanceof Error) || typeof code !== "string") return null;
    if (code === "incompatible_response" || code === "updating") return null;
    return {
      text: caught.message,
      wait: code === "busy" || code === "native_busy",
    };
  }

  async function refreshUpdate() {
    if (installedUpdate === null) return;
    try {
      installedUpdate = await request("update.status", {});
    } catch {
      // Keep the last known state; the next poll asks again.
    }
  }

  /** Relaunch to update. Unsaved documents first get a short prompt to save them
   * with their own Save (it works during the update); "Relaunch anyway" then runs
   * each document's existing Discard/Cancel guard. Unsent chat text is not kept
   * and not asked about (the person chose to relaunch). */
  function relaunch() {
    relaunchError = "";
    if (hasReaderDrafts()) {
      savePrompt = true;
      return;
    }
    void relaunchNow();
  }

  async function relaunchNow() {
    savePrompt = false;
    if (!(await confirmReaderClose())) return;
    relaunching = true;
    try {
      await relaunchAfterUpdate();
    } catch (caught) {
      relaunchError = caught instanceof Error ? caught.message : String(caught);
    } finally {
      relaunching = false;
    }
  }

  /** The topbar's Settings toggle. Same surface the chat used to call Operations. */
  $: settingsOpen = operationsOpen;

  /**
   * Settings toggle, and the only way out of the secondary surface.
   *
   * It carries the same lock the old "Back to chat" control did: while a permission
   * change has no confirmed outcome the view that owns it must stay mounted, or its
   * onDestroy would silently clear the lock and sending would resume unpaused.
   */
  function toggleSettings() {
    if (operationsOpen) {
      if (!navigationLocked) view = "chat";
    } else {
      showAppearance++;
      showOperations();
    }
  }

  function showOperations() {
    if (navigationLocked || loading) return;
    // Capture before the shared scroll element is hidden and loses its geometry.
    transcript?.remember();
    view = "operations";
  }

  function showChat() {
    // Blocked while a lock is set so a pending change is never unmounted away:
    // ReminderAccess clears its own lock in onDestroy, and Notebook does the
    // same for a note removal.
    if (navigationLocked) return;
    view = "chat";
    void openWorkspace("journal");
  }

  async function listConversations(append = false) {
    if (listing) return;
    listing = true;
    try {
      const page = await readChat(
        "conversations.list",
        { cursor: append ? conversationCursor : null },
        () => !destroyed,
      );
      if (destroyed) return;
      conversations = append ? [...conversations, ...page.items] : page.items;
      conversationCursor = page.next_cursor;
    } finally {
      listing = false;
    }
  }

  async function loadBody(turnId: string, ref: BodyRef, token = generation) {
    if (bodyLoading[ref.body_id]) return;
    bodyLoading = { ...bodyLoading, [ref.body_id]: true };
    const previous = bodies[ref.body_id];
    const offset = previous?.end ?? 0;
    const scope = selected;
    const current = () =>
      !destroyed && token === generation && selected === scope;
    try {
      const args = {
        conversation_id: scope,
        turn_id: turnId,
        body_id: ref.body_id,
        offset,
        maximum_bytes: 16384,
      };
      let part: Body;
      try {
        part =
          ref.role === "user" && (!previous || previous.images)
            ? await readChat("body.view", args, current)
            : await readChat("body.read", args, current);
      } catch (caught) {
        if (
          !(caught instanceof Error) ||
          !("code" in caught) ||
          caught.code !== "image_view_size"
        )
          throw caught;
        notice = caught.message;
        part = await readChat("body.read", args, current);
      }
      if (token !== generation || destroyed) return;
      if (
        part.body_id !== ref.body_id ||
        part.offset !== offset ||
        part.end < offset ||
        part.end > part.total_bytes ||
        part.complete !== (part.end === part.total_bytes) ||
        (!part.complete && part.end === offset) ||
        new TextEncoder().encode(part.content).length !== part.end - offset ||
        (previous &&
          (previous.sha256 !== part.sha256 ||
            previous.total_bytes !== part.total_bytes ||
            previous.source_sha256 !== part.source_sha256))
      ) {
        throw new Error("Body page identity or extent changed.");
      }
      bodies = {
        ...bodies,
        [ref.body_id]: {
          ...part,
          content: (previous?.content ?? "") + part.content,
        },
      };
    } catch (caught) {
      if (token === generation) failure(caught);
    } finally {
      if (token === generation)
        bodyLoading = { ...bodyLoading, [ref.body_id]: false };
    }
  }

  setContext<ReplyImageReader>(REPLY_IMAGE, async (turnId, reference) => {
    const scope = selected,
      token = generation;
    const result = await request("reply.image", {
      conversation_id: scope,
      turn_id: turnId,
      reference,
    });
    if (destroyed || token !== generation || scope !== selected)
      throw new Error("This conversation is no longer open.");
    if (
      reference.startsWith("visual:") &&
      "visual:" + result.sha256 !== reference
    )
      throw new Error("This picture has changed.");
    return "data:" + result.mime_type + ";base64," + result.data;
  });

  const loadImage: ImageReader = async (turnId, bodyId, source, image) => {
    const scope = selected,
      token = generation;
    const result = await request("body.image", {
      conversation_id: scope,
      turn_id: turnId,
      body_id: bodyId,
      index: image.index,
      source_sha256: source,
    });
    if (destroyed || token !== generation || scope !== selected)
      throw new Error("This conversation is no longer open.");
    if (
      result.body_id !== bodyId ||
      result.source_sha256 !== source ||
      ["index", "sha256", "width", "height", "bytes", "mime_type"].some(
        (key) =>
          result[key as keyof typeof result] !==
          image[key as keyof typeof image],
      )
    )
      throw new Error("Image identity changed. Reopen the conversation.");
    return `data:${result.mime_type};base64,${result.data}`;
  };

  async function initialBodies(
    items: Turn[],
    token: number,
    keepLoaded = false,
  ) {
    // One bounded extent per visible body. Continuation always requires an
    // explicit user action; opening a page never drains a whole large answer.
    for (const turn of items)
      for (const ref of turn.bodies) {
        if (token !== generation || destroyed) return;
        // Submitting another exchange must not reread or extend an already
        // visible body: partial-page continuation still belongs to the reader.
        if (keepLoaded && bodies[ref.body_id]) continue;
        await loadBody(turn.id, ref, token);
      }
  }

  async function openConversation(
    id: string,
    submittedText?: string,
    removedTurnId?: string,
  ) {
    if (navigationLocked) return;
    const keepTranscript =
      submittedText !== undefined && id === selected && loaded;
    transcript?.remember();
    indexOpen = false;
    notebookOpen = false;
    clearTimeout(titleTimer);
    const token = keepTranscript ? generation : ++generation;
    if (selected !== id) {
      fileVisit++;
      selectedSkill = null;
      pictures.reset();
      requestedPicture = "";
      // A line said about one conversation does not follow the reader into
      // another. A recovery says its line again once its conversation is open.
      notice = "";
    }
    selected = id;
    if (!keepTranscript) {
      conversationMessageBytes = null;
      loading = true;
      loaded = false;
      turns = [];
      bodies = {};
      bodyLoading = {};
      inspections = {};
      before = null;
      inspectTurnId = "";
    }
    stream = null;
    streamPaused = false;
    statusAt = 0;
    error = "";
    try {
      const page = await readChat(
        "turns.page",
        { conversation_id: id, page_size: turnPageSize },
        () => !destroyed && token === generation && selected === id,
      );
      if (token !== generation || destroyed) return;
      conversationMessageBytes = page.maximum_message_bytes ?? null;
      const saved = !keepTranscript ? readingPositions.get(id) : undefined;
      if (saved && !saved.following && saved.anchorSequence) {
        // Restore only as far as the entry the reader actually left. Compare
        // sequences as integers, not floating point or timestamps. A deleted
        // anchor cannot make us drain the rest of the conversation indefinitely.
        const anchor = BigInt(saved.anchorSequence);
        const cursors = new Set<string>();
        while (
          page.items.length &&
          BigInt(page.items[0].sequence) > anchor &&
          page.next_cursor
        ) {
          const cursor = page.next_cursor;
          if (cursors.has(cursor))
            throw new Error(
              "Earlier messages could not be restored. Please reopen the conversation.",
            );
          cursors.add(cursor);
          const older = await request("turns.page", {
            conversation_id: id,
            before: cursor,
            page_size: turnPageSize,
          });
          if (token !== generation || destroyed) return;
          if (
            older.items.length &&
            BigInt(older.items.at(-1)!.sequence) >=
              BigInt(page.items[0].sequence)
          )
            throw new Error(
              "Earlier message order changed. Please reopen the conversation.",
            );
          page.items = [...older.items, ...page.items];
          page.next_cursor = older.items.length ? older.next_cursor : null;
        }
        if (!page.items.some((turn) => turn.id === saved.anchorId)) {
          readingPositions.delete(id);
          writeBookmark(stateId, null);
          // A deliberate deletion already has its own confirmation. Losing that
          // exact reading anchor is expected, not another persistent warning.
          if (saved.anchorId !== removedTurnId)
            notice =
              "The saved reading position is no longer available. Showing the retained messages.";
        }
      }
      // Navigation restores a position only after every initial body extent is
      // available. Publishing the page first makes history look like live growth
      // and starts a long follow animation through the selected conversation.
      await initialBodies(page.items, token, keepTranscript);
      if (token !== generation || destroyed) return;
      const anchorTurn =
        saved && page.items.find((turn) => turn.id === saved.anchorId);
      // Restore only the extra text the reader had explicitly opened in this
      // anchored entry. Other large bodies keep their ordinary first extent.
      for (const ref of anchorTurn?.bodies ?? []) {
        const end = saved?.bodyEnds?.[ref.body_id] ?? 0;
        while (
          bodies[ref.body_id] &&
          !bodies[ref.body_id].complete &&
          bodies[ref.body_id].end < end
        ) {
          const previous = bodies[ref.body_id].end;
          await loadBody(anchorTurn!.id, ref, token);
          if (token !== generation || destroyed) return;
          if ((bodies[ref.body_id]?.end ?? 0) <= previous) break;
        }
      }
      if (keepTranscript) {
        // Keep the mounted reader and its earlier pages while the new exchange
        // loads. The draft was already cleared on acceptance; a slower body read
        // must not consume text typed since that acknowledgement.
        const current = new Map(page.items.map((turn) => [turn.id, turn]));
        const existing = new Set(turns.map((turn) => turn.id));
        if (!turns.length) before = page.next_cursor;
        turns = [
          ...turns.map((turn) => current.get(turn.id) ?? turn),
          ...page.items.filter((turn) => !existing.has(turn.id)),
        ];
      } else {
        turns = page.items;
        before = page.next_cursor;
      }
      // The native page cursor is authoritative about retained earlier entries.
      loaded = true;
      if (!keepTranscript && !readingPositions.has(id))
        writeBookmark(stateId, {
          conversationId: id,
          position: {
            top: 0,
            following: true,
            anchorId: "",
            anchorOffset: 0,
          },
        });
      // Read the freshly loaded page for running work in this conversation.
      const running = turns.find((turn) => turn.status === "running");
      if (running) {
        active = running.id;
        schedulePoll();
      } else if (active && turns.some((turn) => turn.id === active)) {
        // The turn being tracked is on this page and is no longer running, so it
        // has finished. Clearing it here stops a submit that returned "running"
        // from leaving a stale Stop button and a blocked composer behind.
        active = null;
      }
      // Otherwise the tracked turn belongs to a different conversation. `active`
      // is the global owned-turn tracker, and this page is not authoritative
      // about it, so cross-conversation ownership is retained until that turn's
      // terminal outcome is actually known.
    } catch (caught) {
      if (!destroyed && token === generation) {
        // A submission was already acknowledged. Keep ownership and offer
        // a fresh transcript read even if its first page never arrived.
        if (active && (keepTranscript || !turns.length)) streamPaused = true;
        failure(caught);
      }
    } finally {
      if (token === generation) {
        loading = false;
        scheduleTitle(0);
      }
    }
  }

  async function earlier() {
    if (!before || loading) return;
    transcript?.holdReadingPosition();
    const token = generation;
    loading = true;
    try {
      const page = await request("turns.page", {
        conversation_id: selected,
        before,
        page_size: turnPageSize,
      });
      if (token !== generation || destroyed) return;
      await initialBodies(page.items, token);
      if (token !== generation || destroyed) return;
      // Publish the complete first body extents together. The reader can retain
      // its anchor without repeatedly jumping as newly prepended bodies grow.
      turns = [...page.items, ...turns];
      before = page.next_cursor;
    } catch (caught) {
      if (token === generation) failure(caught);
    } finally {
      if (token === generation) loading = false;
    }
  }

  function schedulePoll() {
    clearTimeout(pollTimer);
    if (
      !destroyed &&
      active &&
      !streamPaused &&
      document.visibilityState === "visible"
    )
      pollTimer = setTimeout(
        poll,
        streamingEnabled && turns.some((turn) => turn.id === active) ? 60 : 500,
      );
  }

  async function poll() {
    if (
      !active ||
      polling ||
      destroyed ||
      document.visibilityState !== "visible"
    )
      return;
    polling = true;
    const id = active;
    const token = generation;
    const stopping = stoppingTurn;
    const tracking = () =>
      !destroyed &&
      token === generation &&
      active === id &&
      stopping === stoppingTurn &&
      document.visibilityState === "visible";
    try {
      const displayed = turns.some((turn) => turn.id === id);
      if (streamingEnabled && displayed) {
        const previous = stream?.turn_id === id ? stream : null;
        const page = await readChat(
          "turn.stream",
          {
            turn_id: id,
            epoch: previous?.epoch ?? null,
            offset: previous?.end ?? 0,
            maximum_bytes: 32768,
          },
          tracking,
        );
        if (destroyed || active !== id || token !== generation) return;
        if (page.conversation_id !== selected)
          throw new Error("Progress belongs to another conversation.");
        const next = appendPage(previous, page, id);
        // Stats/phase-only updates leave the exact text prop unchanged.
        stream = next;
        if (next.status === "running" && Date.now() - statusAt < 500) return;
        if (next.status !== "running" && !next.caught_up) return;
      }
      const current = await readChat("turn.status", { turn_id: id }, tracking);
      if (destroyed || active !== id || token !== generation) return;
      if (
        current.id !== id ||
        (displayed && current.conversation_id !== selected)
      )
        throw new Error("Status belongs to another response.");
      statusAt = Date.now();
      streamPaused = false;
      if (token === generation && current.conversation_id === selected) {
        if (
          current.status !== "running" &&
          streamingEnabled &&
          stream?.status === "running"
        )
          return;
        if (current.status !== "running" && stream?.turn_id === id) {
          const body = await savedBody(stream, current);
          if (destroyed || token !== generation || active !== id) return;
          if (body) bodies = { ...bodies, [body.body_id]: body };
          stream = null;
        }
        turns = turns.map((turn) => (turn.id === id ? current : turn));
        if (current.status !== "running") {
          for (const ref of current.bodies)
            if (!bodies[ref.body_id]) await loadBody(id, ref, token);
        }
      }
      if (current.status !== "running") {
        active = null;
        scheduleTitle(0);
      }
    } catch (caught) {
      if (!tracking()) return;
      failure(caught);
      // Preserve foreground ownership while progress is unavailable. Refresh
      // reconnects read-only; Stop stays reachable and Send cannot race the turn.
      streamPaused = true;
    } finally {
      polling = false;
      schedulePoll();
    }
  }

  async function inspect(id: string, more = false) {
    const token = generation;
    try {
      const page = await request("turn.inspect", {
        turn_id: id,
        cursor: more ? inspections[id]?.next_cursor : null,
      });
      if (token !== generation || destroyed) return;
      inspections = {
        ...inspections,
        [id]: {
          ...page,
          items: more ? [...inspections[id].items, ...page.items] : page.items,
        },
      };
    } catch (caught) {
      if (token === generation) failure(caught);
    }
  }

  /** Inspection detail lives in the secondary view; this is its entry point. */
  async function openInspection(id: string) {
    if (controlsLocked) return;
    inspectTurnId = id;
    showInspection++;
    await inspect(id);
    if (!destroyed) view = "operations";
  }

  async function cancel() {
    if (!active || stoppingTurn === active) return;
    const id = active;
    stoppingTurn = id;
    try {
      await request("turn.cancel", { turn_id: id });
      // Acknowledgement is only a request. Keep the activity row and submission
      // guard until polling observes the saved terminal state.
      await poll();
    } catch (caught) {
      if (stoppingTurn === id) stoppingTurn = null;
      failure(caught);
    }
  }

  async function exchangeAction(
    turnId: string,
    action: "save_memory" | "exclude" | "delete",
    text: string,
  ) {
    if (ownerBusy || !selected) return;
    sending = true;
    error = "";
    exchangeIntent = {
      conversation_id: selected,
      turn_id: turnId,
      action,
      text,
      mutation_key: identity(),
    };
    try {
      const result = await request("exchange.action", exchangeIntent);
      exchangeIntent = null;
      showExchangeNotice(
        result.action === "save_memory"
          ? "Memory saved."
          : result.action === "delete"
            ? "Exchange deleted."
            : "Excluded from future recall. The transcript stays here.",
      );
      await listConversations();
      await openConversation(
        result.conversation_id,
        undefined,
        action === "delete" ? turnId : undefined,
      );
    } catch (caught) {
      failure(caught);
      // Even an application failure can follow a durable commit. The native
      // journal resolves the same intent; never submit another copy automatically.
      unconfirmed = "change";
      uncertain = true;
      try {
        let result = await reconcilePending();
        if (result.status === "none" && exchangeIntent)
          result = await request("mutation.lookup", {
            kind: "exchange.action",
            mutation_key: exchangeIntent.mutation_key,
          });
        if (result.status === "absent") {
          uncertain = false;
          exchangeIntent = null;
        } else if (
          result.status === "accepted" &&
          result.kind === "exchange.action"
        ) {
          uncertain = false;
          exchangeIntent = null;
          showExchangeNotice("Saved change recovered. Nothing was repeated.");
          await listConversations();
          await openConversation(
            result.conversation_id,
            undefined,
            action === "delete" ? turnId : undefined,
          );
          return;
        }
      } catch {
        /* Keep the pending intent and composer lock for explicit recovery. */
      }
      throw caught;
    } finally {
      sending = false;
    }
  }

  /** Ask the record about the pending request. `absent` is the sentence for a
   * record that holds nothing; without it the sentence follows what was pending. */
  async function resolve(absent?: string) {
    error = "";
    try {
      let result = await reconcilePending();
      if (result.status === "none" && exchangeIntent) {
        result = await request("mutation.lookup", {
          kind: "exchange.action",
          mutation_key: exchangeIntent.mutation_key,
        });
      }
      if (result.status === "none" && (intent || createKey)) {
        result = await request("mutation.lookup", {
          kind: intent ? "turn.submit" : "conversation.create",
          mutation_key: intent?.mutation_key ?? createKey!,
        });
      }
      uncertain = false;
      if (result.status === "accepted" || result.status === "removed") {
        exchangeIntent = null;
        notice =
          result.status === "removed"
            ? "This exchange was already deleted. Nothing was resubmitted."
            : result.kind === "exchange.action"
              ? "Saved exchange action recovered. Nothing was repeated."
              : result.kind === "note.remove"
                ? "Saved note removal confirmed. No operation was repeated."
                : "Saved acceptance recovered. No message was resubmitted.";
        // A creation receipt acknowledges no message text. Clear only the
        // exact draft whose submission was established by this receipt.
        if (
          result.kind === "turn.submit" &&
          intent &&
          result.mutation_key === intent.mutation_key &&
          result.conversation_id === intent.conversation_id
        ) {
          if (draft === intent.text) draft = "";
          pictures.accepted(intent.picture);
          intent = null;
        }
        if (
          result.kind === "conversation.create" &&
          result.mutation_key === createKey
        )
          createKey = null;
        await listConversations();
        // Recovery may reveal a note removal, which belongs to the chat view.
        // This is still a view change, so it respects the same lock rule.
        showChat();
        const recoveredLine = notice;
        await openConversation(result.conversation_id);
        notice ||= recoveredLine;
        if (result.kind === "note.remove") {
          notebookOpen = true;
          view = "operations";
        }
      } else {
        notice =
          absent ??
          (unconfirmed === "change"
            ? "It was not saved. Nothing changed."
            : unconfirmed === "message"
              ? "It did not arrive. Your text is still here, send it again."
              : "It did not arrive.");
      }
    } catch (caught) {
      uncertain = true;
      failure(caught);
    }
  }

  // The top bar's New conversation and Ctrl+N follow the rule the sidebar row
  // had: only when ready and nothing else holds the conversation surface.
  $: canStartConversation =
    state === "ready" &&
    !ownerBusy &&
    !navigationLocked &&
    !loading &&
    !uncertain &&
    !sending &&
    !documentEditing;
  function newConversationKey(event: KeyboardEvent) {
    if (
      event.defaultPrevented ||
      event.isComposing ||
      !(event.ctrlKey || event.metaKey) ||
      event.altKey ||
      event.shiftKey ||
      event.key.toLowerCase() !== "n"
    )
      return;
    // An open dialog (Settings, the welcome window) keeps its own keys.
    if (document.querySelector("dialog[open]")) return;
    event.preventDefault();
    if (canStartConversation) void createConversation();
  }
  // Home's tick boxes complete through the Tasks page, the one owner of task
  // changes and their recovery; it is mounted on first use.
  let tasksView: Tasks | undefined;
  async function completeFromHome(
    task: import("$lib/api/wire.generated").TaskRecord,
    done: boolean,
  ) {
    if (navigationLocked || loading || uncertain || sending)
      return "Kejtu is busy. Try again in a moment.";
    tasksVisited = true;
    await tick();
    return tasksView
      ? tasksView.completeFrom(task, done)
      : "Tasks are unavailable.";
  }
  async function createConversation(projectId = "", moduleId = "") {
    if (sending || uncertain || controlsLocked || active || documentEditing)
      return;
    transcript?.remember();
    clearTimeout(titleTimer);
    generation++;
    selected = "";
    pictures.reset();
    requestedPicture = "";
    releaseDocumentDiscussion();
    documentChatModule = "";
    openDocumentModule = "";
    draftProject = projectId;
    draftModule = moduleId;
    createKey = null;
    writeBookmark(stateId, null);
    selectedSkill = null;
    turns = [];
    bodies = {};
    stream = null;
    streamPaused = false;
    statusAt = 0;
    bodyLoading = {};
    inspections = {};
    before = null;
    inspectTurnId = "";
    notebookOpen = false;
    indexOpen = false;
    loading = false;
    loaded = true;
    error = "";
    notice = "";
    view = "chat";
    workspacePage = "journal";
    await tick();
    transcript?.focusComposer();
  }

  async function send(
    submittedText = draft,
    fromDocument = false,
    onAccepted?: () => void,
  ) {
    if (
      !loaded ||
      loading ||
      active ||
      !submittedText.trim() ||
      (documentEditing && !fromDocument) ||
      sending ||
      uncertain ||
      controlsLocked
    )
      return;
    notebookOpen = false;
    sending = true;
    const beganDraft = !selected;
    const skill = fromDocument ? null : selectedSkill;
    const selection = fromDocument ? null : $pictureChoice;
    // Viewing a local original is not consent to share it: with nothing
    // chosen the message goes without a picture. Avoid sending the chosen
    // one while another version is on screen.
    if (
      !fromDocument &&
      $pictureViewer &&
      selection &&
      selection.action !== "create" &&
      selection.item.id !== $pictureViewer.id
    ) {
      notice =
        "Your message has a different picture. Close the large one to send it, or clear the small one.";
      sending = false;
      return;
    }
    const focusAfterSend =
      document.activeElement?.getAttribute("aria-label") === "Message";
    error = "";
    notice = "";
    try {
      let picture: Arguments["turn.submit"]["picture"];
      if (selection) {
        // Preparing a visual copy has no external effect. A failure here
        // must not enter the uncertain-submit recovery flow.
        try {
          picture = await pictureArgument(
            selection,
            submittedText,
            selected ? conversationMessageBytes : launchMessageBytes,
          );
          if ($pictureChoice !== selection)
            throw Error(
              "The picture selection changed. Check the message before sending.",
            );
        } catch (reason) {
          error = pictureError(reason);
          return;
        }
      }
      if (!selected) {
        // A blank page is local UI state. Persist only for an explicit first send.
        createKey ??= identity();
        const created = await request("conversation.create", {
          mutation_key: createKey,
          ...(draftProject ? { project_id: draftProject } : {}),
          ...(draftModule ? { module_id: draftModule } : {}),
        });
        if (documentChatModule)
          discussionConversation = created.conversation_id;
        selected = created.conversation_id;
        createKey = null;
      }
      if (
        !intent ||
        intent.text !== submittedText ||
        JSON.stringify(intent.picture) !== JSON.stringify(picture) ||
        intent.conversation_id !== selected ||
        JSON.stringify(intent.skill ?? null) !== JSON.stringify(skill)
      ) {
        intent = {
          mutation_key: identity(),
          conversation_id: selected,
          expected_previous_turn_id: turns.at(-1)?.id ?? null,
          text: submittedText,
          ...(picture ? { picture } : {}),
          ...(skill ? { skill: { ...skill } } : {}),
        };
      }
      const submitted = intent;
      const accepted = await request("turn.submit", submitted);
      if (!fromDocument) $pictureViewer = null;
      if (submitted.picture && submitted.picture.action !== "discuss")
        requestedPicture = accepted.turn_id;
      pictures.accepted(submitted.picture);
      intent = null;
      // Acceptance owns the one-time draft clear, before slower transcript reads
      // or the reply. Never clear again on completion: even identical text typed
      // after this acknowledgement is a new draft. Document instructions have
      // their own owner and must not consume the ordinary conversation draft.
      if (!fromDocument && draft === submitted.text) draft = "";
      onAccepted?.();
      active = accepted.status === "running" ? accepted.turn_id : null;
      if (beganDraft) {
        try {
          await listConversations();
        } catch (caught) {
          failure(caught);
        }
      }
      await openConversation(submitted.conversation_id, submitted.text);
      schedulePoll();
      return accepted;
    } catch (caught) {
      unconfirmed = fromDocument ? "document" : "message";
      const refusal = answeredRefusal(caught);
      if (refusal !== null) {
        // Still `sending`, so nothing else can be submitted while the record
        // is read. A failed read pauses as any unconfirmed submission does.
        await resolve(
          !refusal.wait
            ? refusal.text
            : fromDocument
              ? `${refusal.text} Send it again in a moment.`
              : `${refusal.text} Your message is kept here, send it again in a moment.`,
        );
        // A first send may have created its conversation before the refusal.
        if (beganDraft && selected && !uncertain) {
          try {
            await listConversations();
          } catch (listed) {
            failure(listed);
          }
        }
      } else {
        uncertain = true;
        failure(caught);
      }
    } finally {
      sending = false;
      await tick();
      if (focusAfterSend && document.activeElement === document.body)
        transcript?.focusComposer();
    }
  }

  async function nativeSmoke() {
    const phase = import.meta.env.VITE_R013_SMOKE;
    if (!["1", "reopen", "delay", "note_delay", "note_reopen"].includes(phase))
      return;
    // Explicit synthetic launcher probes use the same UI actions as a user.
    // Normal reopen never sends or replays any work.
    if (phase === "reopen" || phase === "note_reopen") {
      if (!conversations[0])
        throw new Error("Synthetic reopen conversation missing.");
      await openConversation(conversations[0].conversation_id);
    } else {
      await createConversation();
      draft =
        phase === "delay"
          ? "[[delay]] R013 close while running"
          : phase === "note_delay"
            ? "[[note]] R013 synthetic durable note [[after-commit-delay]]"
            : "R013 native WebView smoke 🌿";
      await send();
    }
    if (phase.startsWith("note_")) {
      const id = turns.at(-1)?.id;
      if (!id) throw new Error("Synthetic note turn missing.");
      // The inspector now lives in the secondary view, so the probe opens it.
      inspectTurnId = id;
      showInspection++;
      view = "operations";
      for (let n = 0; n < 80; n++) {
        await inspect(id);
        if (
          inspections[id]?.items.some(
            (item) =>
              item.kind === "note_outcome" && item.status === "committed",
          )
        )
          break;
        await new Promise((resolve) => setTimeout(resolve, 20));
      }
      await tick();
      if (
        !document
          .querySelector('[aria-label="Turn inspection"]')
          ?.textContent?.includes("committed")
      )
        throw new Error(
          "Native smoke did not render a committed note outcome.",
        );
    } else if (phase !== "delay") {
      while (active && !destroyed)
        await new Promise((resolve) => setTimeout(resolve, 100));
      await tick();
      if (
        !document
          .querySelector(".turns")
          ?.textContent?.includes(
            "Development reply: R013 native WebView smoke 🌿",
          )
      )
        throw new Error("Native smoke did not render the exact stored answer.");
    }
    await recordRendered(phase);
  }

  async function modelsChanged() {
    const hello = await request("hello", {});
    launchProfile = hello.profile;
    launchMessageBytes = hello.maximum_message_bytes ?? null;
    offerHost = hello.capabilities.host_development === true;
    offerPictures = hello.capabilities.pictures === true;
    offerBrowser = hello.capabilities.sidebar_browser === true;
    streamingEnabled = hello.capabilities.streaming === true;
    identityLine = `${hello.provider_mode} · ${hello.profile.model} · context ${hello.profile.context_limit} / reply ${hello.profile.generation_limit} · state ${hello.state_id} · schema ${hello.store_schema_version} · build ${hello.build_fingerprint.slice(0, 12)}`;
  }

  async function load() {
    try {
      const hello = await request("hello", {});
      installedUpdate = hello.update ?? null;
      identityLine = `${hello.provider_mode} · ${hello.profile.model} · context ${hello.profile.context_limit} / reply ${hello.profile.generation_limit} · state ${hello.state_id} · schema ${hello.store_schema_version} · build ${hello.build_fingerprint.slice(0, 12)}`;
      stateId = hello.state_id;
      await refreshOnboarding();
      const bookmark = readBookmark(stateId);
      if (bookmark)
        readingPositions.set(bookmark.conversationId, bookmark.position);
      recoverWeb =
        localStorage.getItem(`kejtu-next.web-settings.v1.${stateId}`) !== null;
      if (recoverWeb) {
        view = "operations";
        webLock = true;
      }
      recoverAccess =
        localStorage.getItem(`kejtu-next.access-settings.v1.${stateId}`) !==
        null;
      if (recoverAccess) view = "operations";
      launchProfile = hello.profile;
      launchMessageBytes = hello.maximum_message_bytes ?? null;
      offerHost = hello.capabilities.host_development === true;
      offerPictures = hello.capabilities.pictures === true;
      offerBrowser = hello.capabilities.sidebar_browser === true;
      streamingEnabled = hello.capabilities.streaming === true;
      capabilities = `New conversations: History ${hello.capabilities.history ? "on" : "off"} · Memory ${hello.capabilities.memory ? "on" : "off"} · Note writes ${hello.capabilities.notes_write ? "on" : "off"}`;
      active = hello.active_turn_id;
      const recovered = await reconcilePending();
      await listConversations();
      if (destroyed) return;
      state = "ready";
      void refreshTaskDue();
      activity = new ActivityBridge(
        hello.process_instance_id,
        () => activityContext,
        (message) => (activityError = message),
      );
      void activity.start();
      if (recovered.status === "accepted" || recovered.status === "removed") {
        notice =
          recovered.status === "removed"
            ? "This exchange was already deleted. Nothing was resubmitted."
            : recovered.kind === "exchange.action"
              ? "Saved exchange action recovered. Nothing was repeated."
              : recovered.kind === "note.remove"
                ? "Previous note removal confirmed. No operation was repeated."
                : "Saved acceptance recovered; no automatic resubmission.";
        const recoveredLine = notice;
        await openConversation(recovered.conversation_id);
        notice ||= recoveredLine;
        if (recovered.kind === "note.remove") {
          notebookOpen = true;
          view = "operations";
        }
      } else if (recovered.status === "absent")
        notice =
          "No recorded acceptance for the previous pending request. Nothing was retried; any unsent text was not recovered.";
      else if (bookmark && !recoverWeb && !recoverAccess) {
        const cursors = new Set<string>();
        while (
          !conversations.some(
            (item) => item.conversation_id === bookmark.conversationId,
          ) &&
          conversationCursor
        ) {
          if (cursors.has(conversationCursor)) break;
          cursors.add(conversationCursor);
          await listConversations(true);
          if (destroyed) return;
        }
        if (
          conversations.some(
            (item) => item.conversation_id === bookmark.conversationId,
          )
        )
          await openConversation(bookmark.conversationId);
        else writeBookmark(stateId, null);
      }
      if (!selected) loaded = true;
      schedulePoll();
      await tick();
      await recordRendered();
      if (
        import.meta.env.VITE_KEJTU_WORKER_SMOKE === "1" &&
        hello.worker_smoke_id
      ) {
        try {
          const { workerDesktopSmoke } = await import("./worker-smoke");
          await workerDesktopSmoke({
            draftProject: createConversation,
            send,
            open: openConversation,
            current: () => selected,
            idle: () => !active && !sending && !loading,
          });
        } catch (problem) {
          await recordRendered("worker_failed");
          throw problem;
        }
      } else await nativeSmoke();
    } catch (caught) {
      state = "unavailable";
      failure(caught);
    } finally {
      await tick();
      await presentWindow().catch(failure);
    }
  }

  onMount(() => {
    try {
      quiet = localStorage.getItem("kejtu-next:journal:quiet") === "true";
    } catch {
      /* Optional layout preference. */
    }
    void load().then(async () => {
      if (destroyed) return;
      if (stateId) {
        await workspace.open(stateId);
        if (destroyed) return;
        chatMessages = new ChatMessages(stateId, updateChatNotices);
        chatMessages.select(selected);
        await chatMessages.start();
      }
      await refreshResearch();
    });
    const sidebarTimer = setInterval(() => {
      void refreshResearch();
      if (document.visibilityState === "visible") {
        void refreshComputerZone();
        void refreshTaskDue();
      }
    }, 15000);
    const updateTimer = setInterval(() => void refreshUpdate(), 3000);
    document.addEventListener("visibilitychange", refreshOnReturn);
    window.addEventListener("focus", refreshOnReturn);
    window.addEventListener("pagehide", rememberBeforeClosing);
    window.addEventListener("beforeunload", rememberBeforeClosing);
    return () => {
      rememberBeforeClosing();
      destroyed = true;
      clearInterval(sidebarTimer);
      clearInterval(updateTimer);
      chatMessages?.stop();
      activity?.stop();
      generation++;
      clearTimeout(pollTimer);
      clearTimeout(titleTimer);
      clearTimeout(exchangeNoticeTimer);
      document.removeEventListener("visibilitychange", refreshOnReturn);
      window.removeEventListener("focus", refreshOnReturn);
      window.removeEventListener("pagehide", rememberBeforeClosing);
      window.removeEventListener("beforeunload", rememberBeforeClosing);
    };
  });
</script>

<svelte:window
  on:resize={() => (compactMargins = window.innerWidth <= 1000)}
  on:keydown={newConversationKey}
/>

<!-- Everything the page has to tell the person: one quiet line each, directly
     above the message field, or at the foot of a page that has no field. The red
     mark is kept for the one line that holds sending back until it is answered. -->
{#snippet messageLines()}
  {#if error && !uncertain}<p class="message-line" role="alert">{error}</p>{/if}
  {#if notice}<p class="message-line" role="status">{notice}</p>{/if}
  {#if streamPaused && selected}<p class="message-line" role="status">
      Progress connection interrupted.
      <button type="button" on:click={() => openConversation(selected)}
        >Reconnect response</button
      >
    </p>{/if}
  {#if activityError}<p class="message-line" role="status">
      Background activity connection unavailable; idle work pauses when its
      lease expires. {activityError}
    </p>{/if}
  {#if uncertain}
    <p class="message-line" role="status">
      <span class="held" aria-hidden="true"></span>
      {unconfirmed === "change"
        ? "Kejtu could not confirm that your last change was saved."
        : "Kejtu could not confirm that your last message arrived."}
      <button type="button" on:click={() => resolve()}>Check</button>
      <!-- What stopped it, kept small: it helps a report, not the person. -->
      {#if error}<span class="detail" role="alert">{error}</span>{/if}
    </p>
  {/if}
  {#if onboardingError && onboarding?.status !== "available"}
    <p class="message-line" role="status">
      Getting-started guidance: {onboardingError}
      <button
        type="button"
        disabled={onboardingBusy}
        on:click={refreshOnboarding}>Refresh guidance</button
      >
    </p>
  {/if}
  {#if noticeStatus && workspacePage === "journal"}
    <div class="message-line" role="status">
      A reminder or check-in needs attention.
      <button
        type="button"
        disabled={noticeActing}
        on:click={() => chatMessages?.recover()}>Check status</button
      >
      {#if noticeActionAbsent}<button
          type="button"
          on:click={() => chatMessages?.keepUnchanged()}>Keep unchanged</button
        >{/if}
      <details><summary>Details</summary>{noticeStatus}</details>
    </div>
  {/if}
{/snippet}

<AppShell
  compact={compactMargins}
  files={!!conversationModule || !!projectFilesModule}
  documentOpen={!!documentModule || standaloneOpen}
  documentTitle={fileModule?.data.title || ""}
  onCloseDocument={closeDocuments}
  onDocumentBounds={(bounds) => (documentBounds = bounds)}
  expanded={workspacePage !== "journal"}
  view={workspacePage}
  {quiet}
  {indexOpen}
  bind:scrollElement
  onReadingFocus={(element) => {
    if (
      workspacePage === "journal" &&
      (element === scrollElement || element.closest(".kept-chat"))
    )
      journalFocus = element;
  }}
  onToggleIndex={toggleIndex}
  {settingsOpen}
  onToggleSettings={toggleSettings}
  settingsLocked={navigationLocked || loading}
  canCreate={canStartConversation}
  onCreate={() => void createConversation()}
>
  {#if state === "loading"}
    <p class="standby">Starting…</p>
  {:else if state === "unavailable"}
    <div class="standby" role="alert">
      <p>Kejtu could not start.</p>
      <p class="reason">{error}</p>
    </div>
  {:else}
    {#if onboarding?.status === "available"}
      <Welcome
        open={!operationsOpen}
        busy={ownerBusy ||
          onboardingBusy ||
          onboardingUncertain ||
          sending ||
          loading}
        error={onboardingError}
        canTour={!draft.trim() && !uncertain && !active}
        onModels={openModels}
        onHelp={() => void finishWelcome(openHelp)}
        onTour={() => void startIntroduction()}
        onDone={() => void finishWelcome()}
        onSkip={() => {
          if (!ownerBusy) void changeOnboarding("skip");
        }}
        onRefresh={refreshOnboarding}
      />
    {/if}
    {#if workspacePage === "home"}
      <Home
        {workspace}
        active={!operationsOpen}
        disabled={navigationLocked ||
          loading ||
          uncertain ||
          sending ||
          documentEditing}
        {researchNew}
        {researchVersion}
        conversations={indexConversations}
        onOpen={openWorkspace}
        onResearch={openResearch}
        onConversation={(id) => {
          void openWorkspace("journal");
          void openConversation(id);
        }}
        onNewConversation={(id, module) => {
          void createConversation(id, module);
        }}
        onReserve={(value) => void workspaceView?.reserve(value)}
        onComplete={completeFromHome}
      >
        {#if !HOME_REMINDERS_MUTED}<HomeReminders
            items={reminderAttention}
            more={attentionMore}
            error={attentionStatus}
            pending={noticeActionPending}
            absent={noticeActionAbsent}
            disabled={ownerBusy || noticeActing}
            zone={$workspace.snapshot?.settings.availability.timezone ?? ""}
            onAct={(item, action, until) => {
              void chatMessages?.attend(item, action, until);
            }}
            onMore={() => {
              void chatMessages?.moreAttention();
            }}
            onRecover={() => {
              void chatMessages?.recover();
            }}
            onKeep={() => {
              void chatMessages?.keepUnchanged();
            }}
            onTask={(ref) => openWorkspace("tasks", "task-ref:" + ref)}
          />{/if}
      </Home>
    {/if}
    <div class="kept-chat" hidden={workspacePage !== "journal"}>
      {#if onboarding?.status === "active" && selected && selected === onboarding.conversation_id}
        <IntroductionLine
          busy={ownerBusy || onboardingBusy || onboardingUncertain}
          onComplete={() => {
            if (!ownerBusy) void changeOnboarding("complete");
          }}
        />
      {/if}
      {#snippet conversationProject()}
        <ConversationProject
          {workspace}
          conversationId={selected}
          bind:draftProject
          onModule={(conversationId, projectId, moduleId) =>
            (conversationModuleContext = {
              conversationId,
              projectId,
              moduleId,
            })}
          onChooseModule={(id) => {
            if (documentChatModule && documentChatModule !== id) {
              documentChatModule = "";
              openDocumentModule = "";
              releaseDocumentDiscussion();
            }
          }}
          bind:draftModule
          disabled={ownerBusy ||
            loading ||
            uncertain ||
            sending ||
            documentEditing}
          onOpen={(id) => openWorkspace("semesters", id)}
        />
      {/snippet}
      {#snippet hostCommands()}
        {#if offerBrowser}<button
            type="button"
            class="browser-toggle"
            title="Open browser beside chat"
            aria-label="Open browser beside chat"
            on:click={() => openChatPane({ kind: "browser" })}
            ><Icon name="globe" size={16} /></button
          >{/if}
        {#if offerHost && selected && !selectedConversation?.imported}
          {#key selected}<HostDevelopment
              conversationId={selected}
              onSession={hostChanged}
              busy={!!active || sending || uncertain || ownerBusy}
            />{/key}
        {/if}
      {/snippet}
      {#key `${selected}:${generation}`}
        <Transcript
          browserAvailable={offerBrowser}
          composerTools={conversationProject}
          composerEndTools={hostCommands}
          status={hasLines && workspacePage === "journal"
            ? messageLines
            : undefined}
          documentDiscussion={$documentDiscussion}
          notices={chatNotices}
          noticesDisabled={ownerBusy || noticeActionPending || noticeActing}
          onNoticeAction={noticeAction}
          {moreNotices}
          onMoreNotices={() => {
            void chatMessages?.refresh(true);
          }}
          bind:this={transcript}
          {scrollElement}
          visible={!settingsOpen && !indexOpen && workspacePage === "journal"}
          positions={readingPositions}
          onRemember={rememberReading}
          canEarlier={!!before}
          onEarlier={earlier}
          {selected}
          imported={selectedConversation?.imported ??
            turns.some((turn) => turn.imported)}
          {turns}
          onExchangeAction={exchangeAction}
          exchangeActionsDisabled={ownerBusy}
          {bodies}
          {stream}
          progressPaused={streamPaused}
          onInspect={controlsLocked ? undefined : openInspection}
          {shellRevision}
          readInspection={(id, cursor, section = "context") =>
            request("turn.inspect", {
              turn_id: id,
              cursor,
              page_size: 50,
              section,
              ...(section === "activity" && shellRevision
                ? { host_revision: shellRevision }
                : {}),
            })}
          {bodyLoading}
          {loading}
          {loaded}
          onMore={loadBody}
          onOpenStudy={openStudySource}
          onImage={loadImage}
          onImageViewer={(open) => (imageViewerOpen = open)}
          showComposer={!selectedConversation?.imported &&
            !turns.some((turn) => turn.imported)}
          bind:draft
          bind:selectedSkill
          maximumMessageBytes={selected
            ? conversationMessageBytes
            : launchMessageBytes}
          composerDisabled={!loaded || loading}
          composerReadOnly={documentEditing ||
            sending ||
            uncertain ||
            controlsLocked ||
            !!active ||
            !loaded}
          {sending}
          working={!!active}
          stopping={stoppingTurn === active && !!active}
          onSend={() => send()}
          onStop={() =>
            documentEditing && $documentDiscussion
              ? $documentDiscussion.actions.stop()
              : cancel()}
        />
      {/key}
    </div>
    <!-- Mounted workspaces and the transcript retain their own drafts/state. -->
    <!-- svelte-ignore a11y_no_noninteractive_tabindex -->
    <div
      class="workspace-surface"
      hidden={(workspacePage === "journal" &&
        !documentModule &&
        !standaloneOpen) ||
        workspacePage === "home"}
      class:document-dock-surface={workspacePage === "journal"}
      bind:this={workspaceSurface}
      tabindex="-1"
      role="region"
      aria-label="Personal planning workspace"
    >
      {#if galleryEntry}<div
          class="picture-collection"
          use:materialPortal={$galleryDock}
          hidden={!$galleryDock}
        >
          <Gallery
            entry={galleryEntry}
            active={!operationsOpen &&
              !!$galleryDock &&
              workspacePage === "journal"}
            bind:dirty={galleryDraft}
            onSettings={pictures.settings}
            onApproved={pictures.approved}
            onDiscuss={(item) => {
              if (item.conversation_id && item.conversation_id !== selected) {
                notice = "Open the picture’s conversation to discuss it.";
                return;
              }
              pictures.choose({ action: "discuss", item });
            }}
            conversation={selected}
            onConversation={(id) => {
              void openWorkspace("journal");
              if (selected !== id) void openConversation(id);
            }}
          />
        </div>{/if}
      {#if tasksVisited}<div
          class="main-task-page"
          hidden={workspacePage !== "tasks"}
        >
          <Tasks
            bind:this={tasksView}
            {stateId}
            {projectTaskOrigin}
            onChanged={() => void refreshTaskDue(true)}
            onOpenProject={(id) => openWorkspace("semesters", id)}
            listVisit={taskListVisit}
            workspaceSnapshot={$workspace.snapshot}
            scope={personalTaskScope}
            scopeVisit={taskScopeVisit}
            active={!operationsOpen && workspacePage === "tasks"}
            {ownerBusy}
            bind:navigationLocked={personalTaskLock}
            onAccess={() => {
              if (navigationLocked || loading) return;
              showAccess++;
              showOperations();
            }}
            openConversation={(id) => {
              showChat();
              void openConversation(id);
            }}
          />
        </div>{/if}
      {#if researchVisited}<div
          class="main-task-page"
          hidden={workspacePage !== "research"}
        >
          <Research
            {stateId}
            active={!operationsOpen && workspacePage === "research"}
            target={researchTarget}
            {ownerBusy}
            onDiscuss={discussResearch}
            onNew={() => void newResearch()}
            onChanged={() => void refreshResearch(true)}
            bind:navigationLocked={researchLock}
          />
        </div>{/if}
      {#if shelfVisited}<div
          class="main-task-page shelf-page"
          hidden={workspacePage !== "shelf"}
        >
          <Packages
            ownerBusy={shelfOwnerBusy}
            bind:navigationLocked={shelfBusy}
            active={!operationsOpen && workspacePage === "shelf"}
            entry={shelfEntry}
            onOpenFiles={() => {
              if (navigationLocked || loading) return;
              showFiles++;
              showOperations();
            }}
          />
        </div>{/if}
      <WorkspaceView
        {workspace}
        view={workspacePage}
        {projectListVisit}
        {projectScopeVisit}
        active={!operationsOpen &&
          workspacePage !== "home" &&
          workspacePage !== "tasks" &&
          workspacePage !== "research" &&
          workspacePage !== "shelf"}
        bind:this={workspaceView}
        fileSidebar={materialSidebar || null}
        courseId={workspaceCourse}
        {conversationModule}
        conversationId={selected}
        {standaloneOpen}
        onClosePreviews={closeDocuments}
        {documentModule}
        onPageFiles={(id) => (projectFilesModule = id)}
        dockBounds={documentBounds}
        onOpenDock={openModuleChat}
        onDocumentsChange={(id, count) => {
          if (moduleDocumentCounts[id] !== count)
            moduleDocumentCounts = { ...moduleDocumentCounts, [id]: count };
          if (!count && documentModule === id) {
            openDocumentModule = "";
            void tick().then(() => transcript?.focusComposer());
          }
        }}
        busy={sending ||
          uncertain ||
          loading ||
          !!active ||
          notebookLock ||
          accessLock ||
          reminderLock ||
          peopleLock ||
          webLock ||
          modelsBusy ||
          shelfBusy ||
          researchLock ||
          backgroundLock ||
          personalTaskLock}
        {navigationLocked}
        onOpen={openWorkspace}
        onNewConversation={(id, module) => {
          void createConversation(id, module);
        }}
        onConversation={(id) => {
          if (!navigationLocked) {
            showChat();
            void openConversation(id);
          }
        }}
        onDiscuss={discussMaterial}
      />
    </div>
    {#if hasLines && workspacePage !== "journal"}
      <div class="page-lines">{@render messageLines()}</div>
    {/if}
  {/if}

  <!-- Settings keeps its controllers mounted inside the shell dialog. -->
  <svelte:fragment slot="surface">
    <Operations
      active={settingsOpen}
      {showHelp}
      {showModels}
      {offerPictures}
      {showPictures}
      canAskHelp={state === "ready" &&
        !!selected &&
        !ownerBusy &&
        !documentEditing}
      onAskHelp={(text) => {
        if (ownerBusy || !selected || documentEditing) return;
        discussResearch(text);
        void openWorkspace("journal");
      }}
      {showAccess}
      {showFiles}
      {showAppearance}
      {workspace}
      onOpenCalendar={openCalendarSettings}
      {personalTaskLock}
      workspaceLocked={workspaceNavigationLocked($workspace) || shelfBusy}
      {researchLock}
      bind:backgroundLock
      {recoverWeb}
      {recoverAccess}
      bind:accessLock
      accessBusy={sending ||
        uncertain ||
        loading ||
        !!active ||
        notebookLock ||
        reminderLock ||
        peopleLock ||
        webLock ||
        modelsBusy ||
        researchLock ||
        backgroundLock ||
        personalTaskLock ||
        $workspace.busy ||
        !!$workspace.pending}
      {stateId}
      {selected}
      {launchProfile}
      {identityLine}
      {capabilities}
      {ownerBusy}
      bind:reminderLock
      webBusy={sending ||
        uncertain ||
        loading ||
        !!active ||
        notebookLock ||
        accessLock ||
        reminderLock ||
        peopleLock ||
        modelsBusy}
      bind:webLock
      bind:peopleLock
      bind:modelsBusy
      onModelsChanged={modelsChanged}
      {notebookLock}
      onNoteRemoved={() => {
        generation++;
        inspections = {};
        inspectTurnId = "";
      }}
      showNotes={notebookOpen}
      {inspectTurnId}
      {showInspection}
      {inspection}
      onMoreInspect={() => inspect(inspectTurnId, true)}
      canRefresh={!!selected && !loading}
      canEarlier={!!before}
      earlierLoading={loading}
      onRefresh={() => selected && openConversation(selected)}
      onEarlier={earlier}
      canInspect={turns.length > 0 && !loading && !controlsLocked}
      onInspectLatest={() => {
        const latest = turns.at(-1);
        if (latest && !loading && !controlsLocked) openInspection(latest.id);
      }}
    >
      <svelte:fragment slot="notes" let:openAccess let:onRemoved>
        {#key selected}<Notebook
            conversationId={selected}
            onAccess={openAccess}
            busy={accessLock ||
              sending ||
              uncertain ||
              loading ||
              !!active ||
              reminderLock ||
              peopleLock ||
              webLock}
            bind:locked={notebookLock}
            {onRemoved}
          />{/key}
      </svelte:fragment>
    </Operations>
  </svelte:fragment>

  <!-- Keep one sidebar mounted on every page, preserving its expansion/filter
       and the material portal's owner when switching between work and chat. -->
  <svelte:fragment slot="left">
    <JournalIndex
      homeActive={workspacePage === "home"}
      reminderWaiting={!HOME_REMINDERS_MUTED && reminderAttention.length > 0}
      onHome={() => void openWorkspace("home")}
      unread={unreadChats}
      active={workspacePage === "journal"}
      working={!!active}
      onLatest={(id) => {
        void openWorkspace("journal");
        // Returning to a loaded latest chat keeps its draft and reading position.
        if (id && id !== selected) void openConversation(id);
      }}
      conversations={indexConversations}
      {selected}
      cursor={conversationCursor}
      {listing}
      disabled={state !== "ready" ||
        navigationLocked ||
        loading ||
        uncertain ||
        sending ||
        documentEditing}
      onOpen={(id) => {
        void openWorkspace("journal");
        void openConversation(id);
      }}
      onMore={() => listConversations(true).catch(failure)}
    />
    <StudyNav
      {researchNew}
      tasksDue={firstTaskDue !== null && firstTaskDue <= taskToday}
      snapshot={$workspace.snapshot}
      view={workspacePage}
      onOpen={(destination) => {
        if (
          navigationLocked ||
          loading ||
          uncertain ||
          sending ||
          documentEditing
        )
          return;
        if (destination === "tasks") taskListVisit++;
        if (destination === "research") openResearch();
        else void openWorkspace(destination);
      }}
      disabled={state !== "ready" ||
        navigationLocked ||
        loading ||
        uncertain ||
        sending ||
        documentEditing}
    />
  </svelte:fragment>
  <!-- Resources have their own scroll area; they must not carry navigation away. -->
  <div slot="files" class="material-sidebar" bind:this={materialSidebar}></div>
</AppShell>

{#if fileView}
  {#key fileView}<ChatFileViewer
      conversation={fileView.conversation}
      initial={fileView.preview}
      onDismiss={() => (fileView = null)}
    />{/key}
{/if}

{#if state === "ready"}<WorkspaceNotice
    {workspace}
    floating
    update={installedUpdate}
    {relaunching}
    {relaunchError}
    onRelaunch={relaunch}
    {savePrompt}
    onKeepWorking={() => (savePrompt = false)}
    onRelaunchAnyway={() => void relaunchNow()}
  />{/if}

{#if exchangeNotice}
  <div class="exchange-notice" role="status">{exchangeNotice}</div>
{/if}

<style>
  .browser-toggle {
    display: grid;
    place-items: center;
    align-self: center;
    flex: none;
    width: 28px;
    height: 28px;
    padding: 0;
    background: transparent;
    border: 0;
    border-radius: var(--ke-radius-sm);
    color: var(--ke-text-secondary);
    cursor: pointer;
  }
  .browser-toggle:hover,
  .browser-toggle:focus-visible {
    color: var(--ke-text-primary);
    background: var(--ke-surface-raised);
  }
  .document-dock-surface {
    height: 0;
    min-height: 0;
    margin: 0;
    padding: 0;
  }

  .main-task-page {
    min-width: 0;
  }
  .main-task-page[hidden] {
    display: none;
  }
  .exchange-notice {
    position: fixed;
    z-index: 50;
    bottom: max(24px, env(safe-area-inset-bottom));
    left: 50%;
    transform: translateX(-50%);
    width: max-content;
    max-width: calc(100vw - 2rem);
    box-sizing: border-box;
    padding: 8px 12px;
    border: 1px solid var(--ke-border);
    border-radius: var(--ke-radius-sm);
    background: var(--ke-surface-raised);
    color: var(--ke-text-secondary);
    font-size: var(--ke-text-sm);
    box-shadow: var(--ke-shadow-panel);
    pointer-events: none;
    animation: ke-dialog-in var(--ke-motion-base) var(--ke-motion-ease);
  }
  .picture-collection {
    padding: 16px;
    min-width: 0;
    /* The light around a picture ends with the panel, not with the words. */
    box-sizing: border-box;
    min-height: 100%;
    overflow: clip;
  }
  .picture-collection[hidden] {
    display: none;
  }
  .kept-chat[hidden],
  .workspace-surface[hidden] {
    display: none !important;
  }
  /* One quiet line per message: no band, the secondary text colour, and an
     inset that puts its first letter above the draft's first letter. */
  .message-line {
    margin: 0;
    padding: 0 var(--ke-space-4);
    color: var(--ke-text-secondary);
    font-size: var(--ke-text-sm);
    line-height: 1.5;
  }
  .message-line + .message-line {
    margin-top: var(--ke-space-1);
  }
  /* Only the line that holds sending back until it is answered carries a mark. */
  .held {
    display: inline-block;
    width: 6px;
    height: 6px;
    margin-right: var(--ke-space-1);
    border-radius: 50%;
    background: var(--ke-danger);
    vertical-align: 0.12em;
  }
  .message-line button {
    margin-left: var(--ke-space-2);
    padding: 1px var(--ke-space-2);
    border: 1px solid var(--ke-border-strong);
    border-radius: var(--ke-radius-sm);
    background: var(--ke-surface-raised);
    color: var(--ke-text-primary);
    font: inherit;
    cursor: pointer;
  }
  .message-line button:disabled {
    opacity: 0.5;
    cursor: default;
  }
  .message-line details {
    margin-top: var(--ke-space-1);
  }
  .message-line .detail {
    display: block;
    padding-left: calc(6px + var(--ke-space-1));
    color: var(--ke-text-tertiary);
    font-size: var(--ke-text-xs);
  }
  /* Before the page exists there is nothing to attach a line to: plain text in
     the middle of the column (the shell stretches the column for it). */
  .standby {
    margin: auto;
    color: var(--ke-text-secondary);
    font-size: var(--ke-text-base);
    text-align: center;
  }
  .standby p {
    margin: 0;
  }
  .standby .reason {
    margin-top: var(--ke-space-1);
    color: var(--ke-text-tertiary);
    font-size: var(--ke-text-xs);
  }
</style>
