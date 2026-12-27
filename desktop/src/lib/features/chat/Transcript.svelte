<script lang="ts">
  import ChatPictureView from "../pictures/ChatPictureView.svelte";
  import { PICTURE_CHAT, type PictureChat } from "../pictures/chat-pictures";
  import { readable } from "svelte/store";
  const pictureChat = getContext<PictureChat | undefined>(PICTURE_CHAT);
  const enlarged = pictureChat?.viewer ?? readable(null);
  import PictureCard from "../pictures/PictureCard.svelte";
  import { land } from "../pictures/picture-motion";
  import ChatNoticeCard from "./ChatNotice.svelte";
  import type { ChatNotice } from "$lib/features/reminders/messages";
  export let notices: ChatNotice[] = [];
  export let noticesDisabled = false;
  export let onNoticeAction: (
    item: ChatNotice,
    action: "present" | "later" | "dismiss",
  ) => Promise<void> = async () => {};
  export let moreNotices = false;
  export let onMoreNotices: () => void = () => {};

  import type { SkillSelection } from "$lib/api/wire.generated";
  export let maximumMessageBytes: number | null = null;
  export let selectedSkill: SkillSelection | null = null;
  import { getContext, onDestroy, onMount, setContext, tick } from "svelte";
  import {
    CHAT_BROWSER,
    OPEN_DESIGN,
    type ChatBrowser,
    type OpenDesign,
  } from "./file-links";
  import type { Snippet } from "svelte";
  import { quietScrollbar } from "$lib/design/quiet-scrollbar";
  import { revealContent } from "$lib/design/page-fade";
  import { editSummary } from "$lib/features/workspace/document-assist";
  import TranscriptBatch from "./TranscriptBatch.svelte";
  import { historyBatches } from "./history-batches";
  import ActivityTimeline from "./ActivityTimeline.svelte";
  import ActivityFold from "./ActivityFold.svelte";
  import { worked, type ReadInspection } from "./reply-activity";
  import ContextLine from "./ContextLine.svelte";
  import ReplyInformation from "./ReplyInformation.svelte";
  import MessageActions from "./MessageActions.svelte";
  import { phaseLabel, type Stream } from "./stream";
  import StudyRequestText from "./StudyRequestText.svelte";
  import type { StudyReference } from "./study-requests";
  export let onOpenStudy:
    ((reference: StudyReference) => Promise<void>) | undefined = undefined;
  import MessageBody from "./MessageBody.svelte";
  import ChatAvatar from "$lib/design/ChatAvatar.svelte";
  import {
    chatAppearance,
    rotatingKejtu,
    stepReading,
  } from "$lib/design/theme";
  import {
    imageParts,
    savedImages,
    type VisibleBody as Body,
    type ImageReader,
  } from "./images";
  import ImageGallery from "./ImageGallery.svelte";
  import Latest from "./Latest.svelte";
  import type { ReadingPosition } from "./reading-position";
  import Composer from "./Composer.svelte";
  import DocumentChat from "./DocumentChat.svelte";
  import type { DocumentDiscussion } from "$lib/features/workspace/document-discussion";
  import Activity from "./Activity.svelte";
  import { readMetrics, shouldFollow } from "./scroll";
  import type { BodyRef, Turn } from "$lib/api/wire.generated";

  export let onImage: ImageReader = async () => {
    throw new Error("Image access is unavailable here.");
  };
  export let onImageViewer: (open: boolean) => void = () => {};

  export let selected = "";
  export let imported = false;
  export let onExchangeAction:
    | ((
        id: string,
        action: "save_memory" | "exclude" | "delete",
        text: string,
      ) => Promise<void>)
    | undefined = undefined;
  export let exchangeActionsDisabled = false;
  /** A collapse affordance is per entry; state is local to this surface. */
  let collapsed: Record<string, boolean> = {};
  let information: string | null = null;
  // An inspection opened during a run keeps its position and open commands
  // through completion. The next inspection starts below the finished reply.
  type ActivityPosition = "live" | "footer";
  let expanded: Record<string, ActivityPosition | undefined> = {};
  let readingActivityAtEnd = false;
  let activityMotion: { id: string; opening: boolean } | undefined;
  function inspectHere() {
    activityMotion = undefined;
    gestureActive = false;
    clearTimeout(gestureTimer);
    holdReadingPosition();
    readingActivityAtEnd = !!scroller && shouldFollow(readMetrics(scroller));
  }
  async function toggleActivity(id: string, position: ActivityPosition) {
    inspectHere();
    const refocus =
      expanded[id] === "live" &&
      document.activeElement?.id === "live-work-" + id;
    expanded[id] = expanded[id] ? undefined : position;
    if (!expanded[id] || position === "footer")
      activityMotion = { id, opening: !!expanded[id] };
    if (refocus) {
      await tick();
      document.getElementById("work-" + id)?.focus({ preventScroll: true });
    }
  }
  function revealActivity() {
    if (!activityMotion?.opening || !scroller || !visible) return;
    const label = document.getElementById("work-" + activityMotion.id);
    const entry = label?.closest("[data-turn]");
    if (!label || !entry || !feed?.contains(label)) return;
    // Follow the growing fold just far enough to see the first rows above
    // the sticky composer. A long list must leave its toggle in reach.
    const top = scroller.getBoundingClientRect().top;
    const bottom = Math.min(
      top + scroller.clientHeight,
      replyBar.getBoundingClientRect().top,
    );
    const end = Math.min(
      entry.getBoundingClientRect().bottom,
      label.getBoundingClientRect().bottom + (bottom - top) / 2,
    );
    if (end > bottom + 0.5) {
      scroller.scrollTop += Math.round(end - bottom);
      captureAnchor();
    }
  }
  async function activityClosed(id: string) {
    // The browser can only settle the scroll range once the list is gone.
    // A scroll gesture or another inspection during the fold takes priority.
    await tick();
    if (
      activityMotion?.id !== id ||
      activityMotion.opening ||
      !visible ||
      !scroller
    )
      return;
    activityMotion = undefined;
    following = shouldFollow(readMetrics(scroller));
    readingActivityAtEnd = false;
    remember();
  }
  async function showDetails(id: string, section: "activity" | "context") {
    if (section === "context") {
      information = id;
      return;
    }
    inspectHere();
    collapsed[id] = false;
    expanded[id] ??= "footer";
    await tick();
    if (!visible || !expanded[id]) return;
    const label = document.getElementById(
      (expanded[id] === "live" ? "live-work-" : "work-") + id,
    );
    label?.focus({ preventScroll: true });
    label?.scrollIntoView?.({ block: "nearest" });
    captureAnchor();
    if (expanded[id] === "footer") {
      activityMotion = { id, opening: true };
      revealActivity();
    }
  }
  export let browserAvailable = false;
  const openDesign = getContext<OpenDesign | undefined>(OPEN_DESIGN);
  setContext<ChatBrowser>(CHAT_BROWSER, {
    get open() {
      return browserAvailable ? openDesign : undefined;
    },
  });
  let informationConversation = selected;
  $: if (selected !== informationConversation) {
    informationConversation = selected;
    activityMotion = undefined;
    readingActivityAtEnd = false;
    expanded = {};
    information = null;
  }
  $: informationTurn = information
    ? turns.find((turn) => turn.id === information)
    : undefined;

  /**
   * Per-turn display data, derived at component level.
   *
   * This must be a reactive declaration rather than a function: Svelte 4
   * instruments component-level variables, so a function that reads `bodies`
   * inside its own body is never re-run when a body extent arrives, and the
   * entry's question would render empty forever.
   */
  // Retain the original turn list for paging and the next message's predecessor.
  $: visibleTurns = turns.filter(
    (turn) =>
      turn.reason !== "coding_update" && turn.reason !== "codex_auto_followup",
  );
  $: turnViews = visibleTurns.map((turn, index) => {
    const userRefs = turn.bodies.filter((ref) => ref.role === "user");
    return {
      turn,
      index,
      userRefs,
      document:
        userRefs.length === 1
          ? editSummary(bodies[userRefs[0].body_id]?.content ?? "")
          : null,
      answerRef: turn.bodies.find((ref) => ref.role !== "user"),
      time: entryTime(turn.created_at),
      day: dayKey(turn.created_at),
      heading: dayHeading(turn.created_at),
      previousDay: index > 0 ? dayKey(visibleTurns[index - 1]?.created_at) : "",
    };
  });

  $: batches = historyBatches(turnViews);
  let forcedEntry = "";

  /**
   * Calendar-day key for a turn, or '' when the turn has no usable timestamp.
   *
   * The journal shows a day heading when the local calendar date changes.
   */
  export function dayKey(value: string | null | undefined): string {
    if (!value) return "";
    const at = new Date(value);
    if (Number.isNaN(at.getTime())) return "";
    return `${at.getFullYear()}-${at.getMonth()}-${at.getDate()}`;
  }

  const timeFormat = new Intl.DateTimeFormat(undefined, {
    hour: "numeric",
    minute: "2-digit",
  });
  const dayFormat = new Intl.DateTimeFormat(undefined, {
    weekday: "long",
    month: "long",
    day: "numeric",
    year: "numeric",
  });

  /** `10:47 PM` — the journal's per-entry time, matching `journal/dates.ts`. */
  export function entryTime(value: string | null | undefined): string {
    if (!value) return "";
    const at = new Date(value);
    if (Number.isNaN(at.getTime())) return "";
    return timeFormat.format(at);
  }

  /** `Wednesday, October 5, 2026` — the journal's day heading. */
  export function dayHeading(value: string | null | undefined): string {
    if (!value) return "Original date unavailable";
    const at = new Date(value);
    if (Number.isNaN(at.getTime())) return "Original date unavailable";
    return dayFormat.format(at);
  }
  export let turns: Turn[] = [];
  export let stream: Stream | null = null;
  export let progressPaused = false;
  export let onInspect: ((id: string) => void) | undefined = undefined;
  export let readInspection: ReadInspection | undefined = undefined;
  export let shellRevision = "";
  export let bodies: Record<string, Body> = {};
  export let bodyLoading: Record<string, boolean> = {};
  export let loading = false;
  export let loaded = false;
  export let canEarlier = false;
  export let onEarlier: () => Promise<void> = async () => {};
  export let onMore: (turnId: string, ref: BodyRef) => void = () => {};

  /**
   * Composer state, passed rather than slotted.
   *
   * A slot cannot reach here: `AppShell` renders `<slot />` into the reading
   * column, and slotted content is not forwarded through a component boundary, so
   * a `slot="composer"` child of the shell never arrives. The composer is a child
   * of this component instead, and its state belongs to the coordinator.
   */
  export let showComposer = false;
  /** Chips the coordinator places in the composer's tool row. */
  export let composerTools: Snippet | undefined = undefined;
  export let composerEndTools: Snippet | undefined = undefined;
  /** What the coordinator has to tell the person, shown directly above the
   * message field. Passed only while there is something to say. */
  export let status: Snippet | undefined = undefined;
  export let draft = "";
  export let composerDisabled = false;
  export let composerReadOnly = false;
  export let sending = false;
  export let working = false;
  export let stopping = false;
  export let onSend: () => void = () => {};
  export let onStop: () => void = () => {};
  export let documentDiscussion: DocumentDiscussion | null = null;
  let documentComposer: DocumentChat | undefined;
  let composer: Composer | undefined;
  export function focusComposer() {
    if (documentDiscussion) documentComposer?.focus();
    else composer?.focus();
  }

  /** The journal shell owns scrolling; standalone hosts can use the local box. */
  export let scrollElement: HTMLElement | undefined = undefined;
  export let visible = true;
  export let positions = new Map<string, ReadingPosition>();
  export let onRemember: (
    id: string,
    position: ReadingPosition,
  ) => void = () => {};
  export let following = true;
  let localScroller: HTMLElement | undefined;
  let scroller: HTMLElement | undefined;
  let feed: HTMLElement | undefined;
  let replyBar: HTMLElement;
  let sizeObserver: ResizeObserver | undefined;
  let gestureTimer: ReturnType<typeof setTimeout> | undefined;
  let detach = () => {};
  let mounted = false;
  let gestureActive = false;
  let anchoredId = "";
  let anchoredOffset = 0;
  let lastFirst = "";
  let lastCount = 0;
  let wasVisible = visible;
  let suspended: ReadingPosition | undefined;
  let restorePending = true;
  let followFrame: number | undefined;
  let lastFollowFrame = 0;
  let requestingEarlier = false;
  let upwardIntent = false;
  let lastScrollTop = 0;

  $: scroller = scrollElement ?? localScroller;
  $: if (mounted && scroller) listen(scroller);
  $: plan(turns);
  $: if (visible !== wasVisible) {
    if (!visible) {
      activityMotion = undefined;
      suspended = remember();
      stopFollowMotion();
    }
    wasVisible = visible;
    if (visible)
      void tick().then(async () => {
        if (suspended) await applyPosition(suspended);
        suspended = undefined;
        settle(true);
      });
  }
  $: if (mounted && loaded && visible && restorePending) {
    restorePending = false;
    // The page faded in when it was opened; history that arrives later fades
    // in with the same timing instead of appearing at once.
    if (selected && feed) revealContent(feed);
    void tick().then(async () => {
      const saved = positions.get(selected);
      if (saved) await applyPosition(saved);
      settle(true);
    });
  }

  function anchorNode(id: string): HTMLElement | undefined {
    // Match identity directly rather than interpolating an ID into CSS.
    return Array.from(
      feed?.querySelectorAll<HTMLElement>("[data-turn]") ?? [],
    ).find((node) => node.dataset.turn === id && !node.hidden);
  }

  function captureAnchor() {
    if (!scroller || !visible || scroller.clientHeight === 0) return;
    const top = scroller.getBoundingClientRect().top;
    // A fast scrollbar jump may enter a parked batch before its intersection
    // callback. Do not replace the bookmark with the distant newest entry.
    const parked = feed?.querySelectorAll<HTMLElement>(
      '[data-suspended="true"]',
    );
    if (
      Array.from(parked ?? []).some((node) => {
        const rect = node.getBoundingClientRect();
        return rect.top <= top && rect.bottom > top;
      })
    ) {
      anchoredId = "";
      return;
    }
    const nodes = Array.from(
      feed?.querySelectorAll<HTMLElement>("[data-turn]") ?? [],
    );
    const node =
      nodes.find(
        (item) => !item.hidden && item.getBoundingClientRect().bottom > top,
      ) ?? nodes.filter((item) => !item.hidden).at(-1);
    if (!node) return;
    anchoredId = node.dataset.turn ?? "";
    anchoredOffset = entryTop(node) - top;
  }

  function entryTop(node: HTMLElement): number {
    // The first entry gains spacing after a prepend. Anchor its
    // content, so that change in the outer box cannot shift the text.
    return (node.querySelector(".entry-meta") ?? node).getBoundingClientRect()
      .top;
  }

  /** Called before a page replacement, hiding the reader or leaving a conversation. */
  export function remember(capture = true): ReadingPosition | undefined {
    if (!scroller || !selected) return undefined;
    if (behindPicture) return behindPicture;
    if (
      !visible ||
      !loaded ||
      loading ||
      restorePending ||
      scroller.clientHeight === 0
    )
      return suspended ?? positions.get(selected);
    if (capture) captureAnchor();
    const position = {
      top: scroller.scrollTop,
      following,
      anchorId: anchoredId,
      anchorOffset: anchoredOffset,
      anchorSequence: turns.find((turn) => turn.id === anchoredId)?.sequence,
    };
    positions.set(selected, position);
    onRemember(selected, position);
    return position;
  }

  // A large picture takes the transcript's place in the shared scroller.
  // Keep the reader's line while it is open and return to it afterwards.
  let behindPicture: ReadingPosition | undefined;
  let pictureOpen = false;
  let lastPicture = "";
  $: if ($enlarged) lastPicture = $enlarged.id;
  $: if (mounted && !!$enlarged !== pictureOpen) {
    if (!pictureOpen) behindPicture = remember();
    pictureOpen = !pictureOpen;
    if (pictureOpen) stopFollowMotion();
    else
      void tick().then(async () => {
        const position = behindPicture;
        behindPicture = undefined;
        // Another conversation may already own the shared scroller.
        if (!mounted) return void land(lastPicture, null);
        if (position) await applyPosition(position);
        settle(true);
        await tick();
        // Only now is its card where the reader left it.
        void land(
          lastPicture,
          scroller?.querySelector<HTMLElement>(
            `[data-picture="${lastPicture}"]`,
          ),
        );
      });
  }

  async function applyPosition(position: ReadingPosition) {
    if (!scroller) return;
    stopFollowMotion();
    forcedEntry = position.anchorId;
    await tick();
    following = position.following;
    anchoredId = position.anchorId;
    anchoredOffset = position.anchorOffset;
    scroller.scrollTop = position.top;
    if (!following) holdAnchor();
  }

  /** Prepending history keeps the current entry at the same screen offset. */
  export function holdReadingPosition() {
    remember();
    stopFollowMotion();
    following = false;
    if (suspended) suspended.following = false;
  }

  function plan(next: Turn[]) {
    const first = next[0]?.id ?? "";
    if (next.length > lastCount && lastFirst && first !== lastFirst) {
      holdReadingPosition();
      // Anchor correction also emits scroll events. End the completed gesture
      // before inserting; those events must not select a newly inserted entry.
      gestureActive = false;
      clearTimeout(gestureTimer);
      void tick().then(() => settle());
    }
    lastFirst = first;
    lastCount = next.length;
  }

  function holdAnchor() {
    if (!scroller || !visible || scroller.clientHeight === 0 || !anchoredId)
      return;
    const node = anchorNode(anchoredId);
    // Initial body pages can arrive later; keep the anchor until it is available.
    if (!node) return;
    const drift =
      entryTop(node) - scroller.getBoundingClientRect().top - anchoredOffset;
    // WebKit rounds scroll offsets to integer pixels. Round deliberately so
    // repeated history prepends do not accumulate a fractional downward drift.
    if (Math.abs(drift) > 0.5)
      scroller.scrollTop = Math.round(scroller.scrollTop + drift);
  }

  function stopFollowMotion() {
    if (followFrame !== undefined) cancelAnimationFrame(followFrame);
    followFrame = undefined;
    lastFollowFrame = 0;
  }

  // Reuse the live query: allocating one on every follow frame creates needless
  // browser work. Its matches value still follows OS preference changes.
  let motionPreference: MediaQueryList | undefined;
  function reduceMotion() {
    motionPreference ??= window.matchMedia?.(
      "(prefers-reduced-motion: reduce)",
    );
    return motionPreference?.matches;
  }

  function followBottom(now: number) {
    followFrame = undefined;
    if (!visible || !loaded || restorePending || !scroller || !following) {
      lastFollowFrame = 0;
      return;
    }
    const target = Math.max(0, scroller.scrollHeight - scroller.clientHeight);
    const distance = target - scroller.scrollTop;
    if (Math.abs(distance) <= 0.75 || reduceMotion()) {
      scroller.scrollTop = target;
      lastFollowFrame = 0;
      return;
    }
    // Retarget one animation as text arrives; never restart a browser smooth
    // scroll on every chunk. Bound speed after a large insertion or paused tab.
    const elapsed = lastFollowFrame ? Math.min(now - lastFollowFrame, 32) : 16;
    lastFollowFrame = now;
    const step = Math.max(
      1,
      Math.min(
        Math.abs(distance) * (1 - Math.exp(-elapsed / 85)),
        elapsed * 1.4,
      ),
    );
    scroller.scrollTop += Math.sign(distance) * step;
    followFrame = requestAnimationFrame(followBottom);
  }

  function settle(immediate = false) {
    if (
      !visible ||
      !loaded ||
      restorePending ||
      pictureOpen ||
      !scroller ||
      scroller.clientHeight === 0
    )
      return;
    if (!following) {
      stopFollowMotion();
      // Native scrolling can advance before its next DOM scroll event. A new
      // streamed line must not restore the previous anchor against that motion.
      if (!gestureActive) {
        holdAnchor();
        revealActivity();
      }
      if (readingActivityAtEnd && !shouldFollow(readMetrics(scroller)))
        readingActivityAtEnd = false;
    } else if (immediate || reduceMotion()) {
      stopFollowMotion();
      scroller.scrollTop = scroller.scrollHeight;
    } else if (followFrame === undefined) {
      followFrame = requestAnimationFrame(followBottom);
    }
  }

  export function toLatest() {
    activityMotion = undefined;
    forcedEntry = "";
    stopFollowMotion();
    anchoredId = "";
    behindPicture = undefined;
    following = true;
    if (scroller && visible) scroller.scrollTop = scroller.scrollHeight;
    remember();
  }

  /** Index navigation shares the same follow owner as wheel and Latest. */
  export async function jumpToEntry(id: string) {
    activityMotion = undefined;
    forcedEntry = id;
    stopFollowMotion();
    following = false;
    gestureActive = false;
    clearTimeout(gestureTimer);
    await tick();
    const node = anchorNode(id);
    if (!node || !scroller) return;
    scroller.scrollTop +=
      node.getBoundingClientRect().top -
      scroller.getBoundingClientRect().top -
      16;
    captureAnchor();
    remember();
  }

  async function earlierMessages() {
    if (
      !selected ||
      !turns.length ||
      !canEarlier ||
      loading ||
      !loaded ||
      requestingEarlier ||
      !visible
    )
      return;
    requestingEarlier = true;
    upwardIntent = false;
    try {
      await onEarlier();
    } finally {
      requestingEarlier = false;
      // Let the prepend render and restore its original anchor before saving;
      // otherwise the new first entry would replace the reader's bookmark.
      await tick();
      settle();
      if (scroller) lastScrollTop = scroller.scrollTop;
      remember(false);
    }
  }

  function finishGestureSoon() {
    clearTimeout(gestureTimer);
    gestureTimer = setTimeout(() => {
      gestureActive = false;
      if (!scroller || !visible) return;
      const atEnd = shouldFollow(readMetrics(scroller));
      const last = visibleTurns.at(-1);
      // Reaching the bottom of an open command is still inspection. Don't
      // pull that command up when the answer arrives underneath it.
      const activity =
        atEnd && last?.status === "running" && expanded[last.id] === "live"
          ? anchorNode(last.id)?.querySelector(".timeline")
          : null;
      readingActivityAtEnd =
        !!activity &&
        activity.getBoundingClientRect().bottom >
          scroller.getBoundingClientRect().top;
      following = atEnd && !readingActivityAtEnd;
      remember();
    }, 120);
  }

  function onGesture(event: Event) {
    // The panel beside the chat shares its scroller, but using it is not
    // reading back in the conversation.
    if (
      event.target instanceof Element &&
      event.target.closest(
        "form, textarea, input, .composer, .column-left, .column-document, .workspace-surface, dialog",
      )
    )
      return;
    // A top-layer viewer still belongs to this DOM subtree. Panning it or
    // opening a thumbnail must not interrupt following or page the journal.
    if (
      event.type === "pointerdown" &&
      event.target instanceof Element &&
      event.target.closest(".image-gallery, .picture-card")
    )
      return;
    if (
      event instanceof KeyboardEvent &&
      ![
        "ArrowUp",
        "ArrowDown",
        "PageUp",
        "PageDown",
        "Home",
        "End",
        " ",
      ].includes(event.key)
    )
      return;
    following = false;
    readingActivityAtEnd = false;
    activityMotion = undefined;
    upwardIntent =
      event instanceof WheelEvent
        ? event.deltaY < 0
        : event instanceof KeyboardEvent
          ? ["ArrowUp", "PageUp", "Home"].includes(event.key)
          : true;
    if (scroller) lastScrollTop = scroller.scrollTop;
    gestureActive = true;
    forcedEntry = "";
    stopFollowMotion();
    anchoredId = "";
    finishGestureSoon();
    // At scrollTop=0 another upward wheel/key may produce no scroll event.
    if (
      (event instanceof WheelEvent || event instanceof KeyboardEvent) &&
      upwardIntent &&
      scroller &&
      scroller.scrollTop <= 48
    )
      void earlierMessages();
  }

  function onScroll() {
    // Restoring an anchor itself emits scroll events. Only real gestures may
    // replace it; otherwise early short body extents would corrupt the saved ID.
    if (gestureActive && !following && visible) {
      captureAnchor();
      // Trackpad momentum may continue after the final wheel/touch event.
      finishGestureSoon();
    }
    if (!scroller) return;
    const movingUp = scroller.scrollTop < lastScrollTop;
    lastScrollTop = scroller.scrollTop;
    if (gestureActive && upwardIntent && movingUp && scroller.scrollTop <= 48)
      void earlierMessages();
  }

  function listen(node: HTMLElement) {
    detach();
    const gestures = ["wheel", "touchmove", "keydown", "pointerdown"] as const;
    for (const name of gestures)
      node.addEventListener(name, onGesture, { passive: true });
    node.addEventListener("scroll", onScroll, { passive: true });
    detach = () => {
      for (const name of gestures) node.removeEventListener(name, onGesture);
      node.removeEventListener("scroll", onScroll);
    };
  }

  // Ordinary completion needs no badge. Retain a small notice only when an
  // answer did not finish; backend details remain available in Settings.
  function notice(status: Turn["status"]): string {
    switch (status) {
      case "running":
        return working
          ? ""
          : "Progress unavailable. Refresh the conversation to check.";
      case "completed":
        return "";
      case "cancelled":
        return "Response stopped.";
      case "failed":
        return "Couldn’t complete the response.";
      case "interrupted":
        return "Response interrupted.";
    }
  }

  onMount(() => {
    mounted = true;
    const saved = positions.get(selected);
    following = saved?.following ?? true;
    if (saved) {
      following = saved.following;
      anchoredId = saved.anchorId;
      anchoredOffset = saved.anchorOffset;
    }
    if (typeof ResizeObserver !== "undefined" && feed) {
      // A draft growing the field moves a followed transcript with it at
      // once; a reply arriving keeps the gliding follow.
      sizeObserver = new ResizeObserver((entries) =>
        settle(entries.some((entry) => entry.target === replyBar)),
      );
      sizeObserver.observe(feed);
      sizeObserver.observe(replyBar);
    }
  });
  // Ctrl + / − / 0 step the conversation text size while this conversation is
  // the open view. No other part of the app uses these keys.
  function readingKeys(event: KeyboardEvent) {
    if (
      !visible ||
      event.defaultPrevented ||
      event.altKey ||
      !(event.ctrlKey || event.metaKey)
    )
      return;
    const step =
      event.key === "+" || event.key === "="
        ? 1
        : event.key === "-"
          ? -1
          : event.key === "0"
            ? 0
            : null;
    if (step === null) return;
    event.preventDefault();
    stepReading(step);
  }
  onDestroy(() => {
    // The coordinator saves before replacing the shared scroll contents. A
    // teardown read would observe a clamped offset from the next conversation.
    if (!scrollElement) remember();
    mounted = false;
    detach();
    sizeObserver?.disconnect();
    stopFollowMotion();
    clearTimeout(gestureTimer);
  });
</script>

<svelte:window on:keydown={readingKeys} />
{#if information && informationTurn}
  <ReplyInformation
    turn={informationTurn}
    {readInspection}
    onClose={() => (information = null)}
  />
{/if}

<div class="wrap" class:external={!!scrollElement}>
  {#if loading && !loaded}
    <p class="loading" role="status">Loading conversation page…</p>
  {/if}

  <div
    class="turns"
    class:behind-picture={!!$enlarged}
    role="region"
    aria-label="Conversation transcript"
    bind:this={localScroller}
    use:quietScrollbar
  >
    <div
      class="feed ke-reading-text"
      class:restoring={restorePending && !!selected}
      bind:this={feed}
    >
      {#if imported && (selected || loaded)}
        <p class="import-notice">
          Imported conversation. Kejtu can recall this history; start a new
          conversation to reply.
        </p>
      {/if}
      {#if selected && loaded && turns.length && (canEarlier || requestingEarlier)}
        <div
          class="history-start"
          aria-live="polite"
          aria-busy={requestingEarlier || loading}
        >
          <button
            type="button"
            class="earlier"
            disabled={loading || requestingEarlier}
            on:click={earlierMessages}
          >
            <svg viewBox="0 0 18 18" width="16" height="16" aria-hidden="true"
              ><path d="m4.5 10.5 4.5-4.5 4.5 4.5" /></svg
            >
            {loading || requestingEarlier
              ? "Loading earlier messages…"
              : "Earlier messages"}
          </button>
        </div>
      {/if}
      {#if moreNotices}<button
          type="button"
          class="earlier"
          on:click={onMoreNotices}>Earlier reminders and check-ins</button
        >{/if}
      {#each batches as batch, batchIndex (batch.key)}
        <TranscriptBatch
          scrollElement={scroller}
          batchId={batch.key}
          pinned={batchIndex === batches.length - 1 ||
            batch.entries.some(
              (view) =>
                view.turn.id === forcedEntry ||
                view.turn.id === information ||
                (expanded[view.turn.id] && !collapsed[view.turn.id]) ||
                view.turn.status === "running",
            )}
        >
          {#each batch.entries as view (view.turn.id)}
            {@const live = stream?.turn_id === view.turn.id ? stream : null}
            {@const open = !!expanded[view.turn.id]}
            {@const inspectingLive = expanded[view.turn.id] === "live"}
            {@const running =
              view.turn.status === "running" &&
              working &&
              !collapsed[view.turn.id]}
            {@const settled =
              !view.turn.imported &&
              view.turn.status !== "running" &&
              (!live || (live.status !== "running" && live.caught_up))}
            {@const ref = view.answerRef}
            {@const body = ref ? bodies[ref.body_id] : undefined}
            <!-- Keep the date heading when the day changes, without a rule. -->
            {#if view.index > 0 && view.day && view.day !== view.previousDay}
              <h2 class="day-divider">{view.heading}</h2>
            {/if}
            <section
              class="turn"
              class:continued={view.index > 0 &&
                !(view.day && view.day !== view.previousDay)}
              class:first-entry={view.index === 0 &&
                !(canEarlier || requestingEarlier)}
              id={`turn-${view.turn.id}`}
              data-turn={view.turn.id}
            >
              <!-- Keep the useful time; actions live together beside the question. -->
              <div class="entry-meta">
                <time
                  datetime={view.turn.created_at ?? undefined}
                  title={view.turn.created_at ?? undefined}>{view.time}</time
                >
              </div>

              <div
                class="query"
                class:without-thumbnail={!$chatAppearance.userThumbnail}
              >
                {#if $chatAppearance.userThumbnail}<ChatAvatar
                    role="user"
                  />{/if}
                <div class="question-text">
                  {#each view.userRefs as ref (ref.body_id)}
                    <div class="question" data-body={ref.body_id}>
                      {#if bodies[ref.body_id]?.images}<StudyRequestText
                          text={bodies[ref.body_id]?.content || ""}
                          complete={bodies[ref.body_id]?.complete ?? false}
                          onOpen={onOpenStudy}
                          disabled={exchangeActionsDisabled}
                        />{:else}{#each imageParts(bodies[ref.body_id]?.content ?? "", bodies[ref.body_id]?.complete ?? false) as part}{#if part.kind === "pending"}<span
                              class="extent"
                              >Image preview needs the remaining message data.</span
                            >{:else if part.kind === "text"}<StudyRequestText
                              text={part.value}
                              complete={bodies[ref.body_id]?.complete ?? false}
                              onOpen={onOpenStudy}
                              disabled={exchangeActionsDisabled}
                            />{/if}{/each}{/if}
                    </div>
                    <ImageGallery
                      onViewerChange={onImageViewer}
                      images={savedImages(
                        bodies[ref.body_id],
                        view.turn.id,
                        onImage,
                      )}
                    />
                    {#if !bodies[ref.body_id]?.complete && !view.document}
                      <p class="extent">
                        {bodies[ref.body_id]
                          ? `${bodies[ref.body_id].end} of ${bodies[ref.body_id].total_bytes} UTF-8 bytes shown`
                          : "No part of this body has been read yet."}
                      </p>
                      <button
                        type="button"
                        class="more-question"
                        disabled={bodyLoading[ref.body_id] ?? false}
                        on:click={() => onMore(view.turn.id, ref)}
                        >{bodies[ref.body_id]
                          ? "More body text"
                          : "Load body text"}</button
                      >
                    {/if}
                  {/each}
                </div>
                <MessageActions
                  collapsed={!!collapsed[view.turn.id]}
                  onToggleAnswer={() =>
                    (collapsed = {
                      ...collapsed,
                      [view.turn.id]: !collapsed[view.turn.id],
                    })}
                  answerText={view.turn.status !== "running" &&
                  (!live || live.status !== "running")
                    ? (live?.content ?? body?.content ?? "")
                    : ""}
                  answerComplete={live
                    ? live.caught_up
                    : (body?.complete ?? !ref)}
                  onDetails={settled
                    ? (section) => showDetails(view.turn.id, section)
                    : undefined}
                  disabled={exchangeActionsDisabled}
                  recallExcluded={view.turn.recall_excluded ?? false}
                  partialRecallExcluded={view.turn.partial_recall_excluded ??
                    false}
                  onAction={onExchangeAction
                    ? (action, text) =>
                        onExchangeAction!(view.turn.id, action, text)
                    : undefined}
                  text={view.userRefs
                    .map((ref) => bodies[ref.body_id]?.content ?? "")
                    .join("")}
                  complete={view.userRefs.length > 0 &&
                    view.userRefs.every((ref) => bodies[ref.body_id]?.complete)}
                  onInspect={onInspect
                    ? () => onInspect?.(view.turn.id)
                    : undefined}
                />
              </div>

              <div
                class="response"
                class:without-thumbnail={!$chatAppearance.kejtuThumbnail}
                id={`reply-${view.turn.id}`}
                hidden={collapsed[view.turn.id]}
              >
                {#if $chatAppearance.kejtuThumbnail}<ChatAvatar
                    role="assistant"
                    working={view.turn.status === "running" &&
                      working &&
                      !progressPaused &&
                      !collapsed[view.turn.id]}
                    phase={live?.phase}
                  />{/if}
                <div class="response-content">
                  {#snippet activityList(position: ActivityPosition)}
                    {#if !collapsed[view.turn.id] && visible}
                      <ActivityFold
                        open={expanded[view.turn.id] === position}
                        onClosed={() => activityClosed(view.turn.id)}
                      >
                        {#if position === "footer"}
                          <p class="worked">{worked(view.turn)}</p>
                        {/if}
                        {#if readInspection && (position === "live" || view.turn.has_activity !== false)}
                          <ActivityTimeline
                            turn={view.turn}
                            narration={live?.narration ? live.content : ""}
                            {shellRevision}
                            {readInspection}
                            paused={progressPaused &&
                              view.turn.status === "running"}
                            onInspect={inspectHere}
                          />
                        {/if}
                      </ActivityFold>
                    {/if}
                  {/snippet}
                  <div
                    class="live-heading"
                    class:active={running || inspectingLive}
                  >
                    {#if running}
                      <Activity
                        showMark={!$rotatingKejtu}
                        paused={progressPaused}
                        turnId={view.turn.id}
                        recentTools={live?.recent_tools ?? []}
                        operation={live?.activity?.operation}
                        shellJobs={live?.shell_jobs ?? []}
                        expanded={open}
                        onToggle={readInspection
                          ? () => toggleActivity(view.turn.id, "live")
                          : undefined}
                        phase={live?.phase}
                        contextCompacted={live?.context_compacted}
                        elapsedSeconds={live?.activity?.elapsed_seconds}
                        label={progressPaused
                          ? "Progress unavailable"
                          : phaseLabel(live?.phase, live?.activity)}
                        {stopping}
                        {onStop}
                      />
                    {:else if inspectingLive}
                      <!-- Keep an open live list anchored above the answer until folded. -->
                      <button
                        class="worked"
                        id={"live-work-" + view.turn.id}
                        type="button"
                        aria-expanded="true"
                        aria-label="Hide live activity"
                        on:click={() => toggleActivity(view.turn.id, "live")}
                        >{worked(view.turn)}</button
                      >
                    {/if}
                  </div>
                  {@render activityList("live")}
                  <!-- Turn identity owns this renderer, never terminal status/body identity. -->
                  <MessageBody
                    turnId={view.turn.id}
                    documentRequestId={view.document?.request_id ?? ""}
                    role={ref?.role === "partial" ? "partial" : "answer"}
                    state={ref?.state ?? "partial"}
                    content={live?.content ?? body?.content ?? ""}
                    narration={live?.narration
                      ? open
                        ? "activity"
                        : "body"
                      : undefined}
                    complete={live ? live.caught_up : (body?.complete ?? !ref)}
                    streaming={!!live && live.status === "running"}
                    working={view.turn.status === "running"}
                    end={live?.end ?? body?.end ?? 0}
                    total={live?.total_bytes ?? body?.total_bytes ?? 0}
                    loading={ref ? (bodyLoading[ref.body_id] ?? false) : false}
                    hideRole
                    hideCopy
                    onMore={() => ref && onMore(view.turn.id, ref)}
                  />
                  {#if notice(view.turn.status)}
                    <p class="notice" role="status">
                      {notice(view.turn.status)}
                    </p>
                    {#if view.turn.status === "failed" && view.turn.detail}
                      <p class="detail">{view.turn.detail}</p>
                    {/if}
                  {/if}
                  {#if view.turn.picture_id && !collapsed[view.turn.id]}
                    {#key view.turn.picture_id}<PictureCard
                        id={view.turn.picture_id}
                      />{/key}
                  {/if}
                  <!-- Wait for the last stream page before showing the footer. -->
                  {#if settled}
                    <ContextLine
                      turn={view.turn}
                      expanded={open}
                      onToggle={() => toggleActivity(view.turn.id, "footer")}
                    />
                    {@render activityList("footer")}
                  {/if}
                </div>
              </div>
            </section>
            {#each notices.filter((item) => item.afterSequence === view.turn.sequence && (!item.pending || !working)) as item (item.id)}
              <ChatNoticeCard
                {item}
                {visible}
                disabled={noticesDisabled}
                onAction={onNoticeAction}
              />
            {/each}
          {/each}
        </TranscriptBatch>
      {/each}
      {#if working && !turnViews.some((view) => view.turn.status === "running" && !collapsed[view.turn.id])}
        {@const local =
          stream?.status === "running" &&
          turns.some((turn) => turn.id === stream?.turn_id)
            ? stream
            : null}
        <!-- Keep cancellation reachable when the active answer is collapsed or
             the reader has opened another conversation. Never duplicate it. -->
        <Activity
          paused={progressPaused}
          turnId={local?.turn_id ?? ""}
          recentTools={local?.recent_tools ?? []}
          operation={local?.activity?.operation}
          shellJobs={local?.shell_jobs ?? []}
          phase={local?.phase}
          contextCompacted={local?.context_compacted}
          elapsedSeconds={local?.activity?.elapsed_seconds}
          label={progressPaused
            ? "Progress unavailable"
            : local
              ? phaseLabel(local.phase, local.activity)
              : turns.some((turn) => turn.status === "running")
                ? "Preparing a response"
                : "Preparing a response in another conversation"}
          {stopping}
          {onStop}
        />
      {/if}
    </div>

    {#if imported && composerTools}
      <!-- Imported history keeps its editable project association at the end. -->
      <div class="composer">{@render composerTools()}</div>
    {/if}
  </div>

  {#if $enlarged && pictureChat}
    <ChatPictureView chat={pictureChat} picture={$enlarged} {visible} />
  {/if}
  <div class="reply-bar" bind:this={replyBar}>
    {#if !$enlarged && !following && !readingActivityAtEnd && turns.length}
      <div class="latest-rail"><Latest visible onLatest={toLatest} /></div>
    {/if}
    {#if status}<div class="status">{@render status()}</div>{/if}
    {#if showComposer && !imported}
      <div class="composer">
        {#if documentDiscussion}
          {#key documentDiscussion}
            <DocumentChat
              bind:this={documentComposer}
              discussion={documentDiscussion}
              {maximumMessageBytes}
              conversationId={selected}
              bind:selectedSkill
              tools={composerTools}
              endTools={composerEndTools}
              disabled={composerDisabled}
              readOnly={composerReadOnly}
              {sending}
              {working}
              {onImageViewer}
            />
          {/key}
        {:else}
          <Composer
            {maximumMessageBytes}
            {onOpenStudy}
            bind:this={composer}
            bind:draft
            conversationId={selected}
            bind:selectedSkill
            tools={composerTools}
            endTools={composerEndTools}
            autoFocus={visible && loaded && turns.length === 0}
            disabled={composerDisabled}
            readOnly={composerReadOnly}
            {sending}
            {onSend}
            {onImageViewer}
          />
        {/if}
      </div>
    {/if}
  </div>
</div>

<style>
  .import-notice {
    color: var(--ke-text-secondary);
    font-size: var(--ke-text-base);
    line-height: 1.5;
    margin: 0 0 1.25rem;
  }
  .feed.restoring {
    /* Keep layout measurable but reveal history only at its restored position. */
    visibility: hidden;
  }

  .wrap {
    position: relative;
    display: flex;
    flex-direction: column;
    min-height: 0;
    flex: 1;
  }
  .loading {
    margin: 0;
    padding: var(--ke-space-2) var(--ke-space-4);
    color: var(--ke-text-tertiary);
    font-size: var(--ke-text-xs);
  }
  .turns {
    position: relative;
    flex: 1;
    min-height: 0;
    display: flex;
    flex-direction: column;
    gap: 1.5rem;
    overflow: auto;
    overscroll-behavior-y: contain;
  }

  .turns {
    /* The journal grid owns all outer insets. */
    padding: 0;
  }

  /* Spacing separates exchanges. */
  .turn.continued {
    margin-top: 1.25rem;
    padding-top: 1.125rem;
  }

  /* The first timestamp starts at the reading column's shared top inset. */
  .turn.first-entry {
    margin-top: 0;
  }
  .history-start {
    display: flex;
    justify-content: center;
    align-items: center;
    min-height: 48px;
    padding: 0.5rem 0;
    color: var(--ke-text-tertiary);
    font-size: var(--ke-text-xs);
  }
  .earlier {
    display: inline-flex;
    align-items: center;
    gap: var(--ke-space-2);
    border: 0;
    border-radius: var(--ke-radius-sm);
    padding: var(--ke-space-2) var(--ke-space-3);
    background: transparent;
    color: inherit;
    font: inherit;
    cursor: pointer;
  }
  .earlier:hover:not(:disabled) {
    color: var(--ke-text-primary);
  }
  .earlier:focus-visible {
    outline: 2px solid var(--ke-text-secondary);
    outline-offset: 2px;
  }
  .earlier:disabled {
    cursor: default;
  }
  .earlier svg {
    fill: none;
    stroke: currentColor;
    stroke-width: 1.25;
    stroke-linecap: round;
    stroke-linejoin: round;
  }

  .entry-meta {
    display: flex;
    align-items: center;
    min-height: 18px;
    margin: 0 0 8px;
    color: var(--ke-text-tertiary);
    font-size: var(--ke-text-3xs);
  }

  /* The day heading keeps its spacing when the calendar date changes. */
  .day-divider {
    margin: 12px 0 0;
    padding-top: 23px;
    color: var(--ke-text-secondary);
    font-family: var(--ke-font-mono);
    font-size: var(--ke-text-2xs);
    font-weight: 400;
    letter-spacing: 0.06em;
  }

  /* Journal questions and responses share the same reading measure. */
  .query {
    min-width: 0;
    display: grid;
    grid-template-columns: 24px minmax(0, 1fr) auto;
    align-items: start;
    gap: var(--ke-space-3);
  }
  .question-text {
    min-width: 0;
  }
  .query.without-thumbnail {
    grid-template-columns: minmax(0, 1fr) auto;
  }

  /* A smaller reading size, with the question distinguished by weight. */
  .question {
    margin: 0;
    white-space: pre-wrap;
    color: var(--ke-text-primary);
    font: var(--ke-chat-user-font);
    overflow-wrap: anywhere;
  }

  /* Continuation for a truncated question, mirroring MessageBody's affordance. */
  .extent {
    margin: var(--ke-space-1) 0 0;
    color: var(--ke-text-tertiary);
    font-size: var(--ke-text-xs);
  }

  .more-question {
    margin-top: var(--ke-space-1);
    padding: 0;
    border: 0;
    background: transparent;
    color: var(--ke-text-tertiary);
    font-size: var(--ke-text-xs);
    text-decoration: underline;
    cursor: pointer;
  }

  /* A compact reading rhythm; finished replies reserve no toolbar row. */
  .response {
    min-width: 0;
    --ke-chat-answer-size: calc(12.5px * var(--ke-reading-scale, 1));
    --ke-chat-answer-inset: 0;
    --ke-chat-line-height: 1.65;
    margin-top: 14px;
    margin-inline: 0;
    display: grid;
    grid-template-columns: 24px minmax(0, 1fr);
    align-items: start;
    gap: var(--ke-space-3);
  }
  .response-content {
    --reply-gap: 0.6rem;
    min-width: 0;
    display: flex;
    flex-direction: column;
    gap: var(--reply-gap);
  }
  .live-heading {
    display: flex;
    align-items: center;
    height: 2rem;
  }
  /* Retire the controls immediately, then ease away their space and gap. */
  .live-heading:not(.active) {
    height: 0;
    margin-bottom: calc(-1 * var(--reply-gap));
  }
  .worked {
    margin: 0;
    background: none;
    border: 0;
    color: var(--ke-text-tertiary);
    font: inherit;
    font-size: var(--ke-text-xs);
    line-height: 1.65;
    padding: 0;
  }
  button.worked {
    cursor: pointer;
  }
  @media (prefers-reduced-motion: no-preference) {
    .live-heading:not(.active) {
      transition:
        height var(--ke-motion-base) var(--ke-motion-ease),
        margin-bottom var(--ke-motion-base) var(--ke-motion-ease);
    }
    .worked {
      animation: ke-fade-in var(--ke-motion-base) var(--ke-motion-ease);
    }
  }
  button.worked:hover,
  button.worked:focus-visible {
    color: var(--ke-text-primary);
  }
  .worked:focus-visible {
    outline: 2px solid var(--ke-border-strong);
    outline-offset: 3px;
  }
  .response.without-thumbnail {
    grid-template-columns: minmax(0, 1fr);
  }
  .notice,
  .detail {
    margin: 0;
    color: var(--ke-text-tertiary);
    font-size: var(--ke-text-xs);
    line-height: 1.6;
  }
  .reply-bar {
    position: sticky;
    bottom: 0;
    z-index: 4;
    flex: none;
    /* Room between the newest reply at rest and the field. The bar's own top
       inset then fades in, so entries scrolling under it soften away. Its
       bottom inset puts the note under the field on the line of Settings,
       the sidebar's last entry. */
    margin-top: var(--ke-space-6);
    padding-block: var(--ke-space-5) 21px;
    background: linear-gradient(
      to bottom,
      transparent,
      var(--ke-surface) var(--ke-space-5)
    );
  }
  /* With the sidebar closed, Settings is the floating button, 3px lower. */
  :global(.journal-grid[data-quiet="true"]) .reply-bar {
    padding-bottom: 18px;
  }
  /* The coordinator's lines rest on the field, close enough to belong to it. */
  .status {
    margin-bottom: var(--ke-space-2);
  }
  .latest-rail {
    position: absolute;
    inset-inline: 0;
    /* Just above the field, over the fade. */
    bottom: calc(100% - var(--ke-space-3));
    display: flex;
    justify-content: center;
    pointer-events: none;
  }
  .latest-rail :global(button) {
    pointer-events: auto;
  }

  /* In the desktop shell the workspace scrolls. Keep the bar in flow so
     the last reply can always scroll clear of the field as a draft grows. */
  .turns.behind-picture {
    display: none;
  }
  .external .turns {
    overflow: visible;
    flex: 1 0 auto;
  }
</style>
