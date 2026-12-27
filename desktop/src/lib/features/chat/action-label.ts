import type { RecentTool, StreamPage } from "$lib/api/wire.generated";
import { partTitle, readableName } from "$lib/features/settings/shelf-names";

// Keys are operation identities from Kejtu's dispatch, never command text or output.
const labels = new Map(
  Object.entries({
    tool_result: "Checking the tool result",
    exec: "Running a command",
    process: "Checking a command",
    create_picture: "Writing the picture instructions",
    list_pictures: "Finding pictures in this chat",
    read_picture: "Looking at a picture",
    web_search: "Searching the web",
    web_read: "Reading a web page",
    read_reference: "Reading the reference",
    search_history: "Searching this conversation",
    read_history: "Reading an earlier message",
    search_memory: "Searching saved memory",
    "search_memory/notebook": "Searching saved notes",
    "search_memory/conversations": "Searching past conversations",
    "search_memory/tools": "Searching saved tool results",
    "search_memory/tags": "Looking up memory tags",
    read_memory: "Reading a saved memory",
    write_note: "Saving a note",
    note_outcome: "Checking the saved note",
    list_skills: "Looking through available skills",
    personal_tasks: "Looking up tasks",
    "personal_tasks/read": "Reading a task",
    "personal_tasks/save": "Saving a task",
    "personal_tasks/transition": "Updating a task",
    reminders: "Checking reminders",
    people: "Working with people records",
    background_interests: "Checking research interests",
    research_tasks: "Checking research tasks",
    "research_tasks/findings": "Reading research findings",
    "research_tasks/result": "Reading a research result",
    "research_tasks/save": "Saving a research task",
    university: "Checking the project workspace",
    "university/materials.list": "Listing project files",
    "university/materials.read": "Reading a project file",
    "university/materials.snapshot": "Reading a project file",
    "university/materials.screenshot":
      "Taking a screenshot of the project preview",
    "university/calendar.view": "Reading the calendar",
    "university/calendar.preview": "Checking the calendar",
    "university/calendar.suggest": "Looking for time on the calendar",
    "university/record.save": "Saving a project record",
    media: "Working with project media",
    mcp_read: "Reading a saved tool result",
    "terminal-use/terminal_run": "Running a terminal command",
    "terminal-use/terminal_output": "Reading terminal output",
    "terminal-use/terminal_cancel": "Stopping a terminal command",
    "quick-terminal/run_command": "Running a command in Quick Terminal",
    "playwright/browser_navigate": "Opening a page in Browser",
    "playwright/browser_snapshot": "Reading the browser page",
    "playwright/browser_click": "Clicking in the browser",
    "pdfcraft/text_extract": "Extracting text from a PDF",
    "pdfcraft/text_find": "Searching a PDF",
    "pdfcraft/page_render": "Rendering a PDF page",
    "gridcraft/read_range": "Reading spreadsheet cells",
    "gridcraft/get_cell": "Reading a spreadsheet cell",
    "gridcraft/inspect_workbook": "Inspecting a spreadsheet",
    "wordcraft/get_text": "Reading document text",
    "wordcraft/render_page": "Rendering a document page",
    "kejtu-files/read_text_file": "Reading a file",
    "kejtu-files/read_multiple_files": "Reading files",
    "kejtu-files/list_directory": "Listing files",
    "kejtu-files/search_files": "Searching shared files",
    "kejtu-files/write_file": "Writing a file",
    "kejtu-files/edit_file": "Editing a file",
  }),
);

export function actionLabel(
  activity?: StreamPage["activity"] | RecentTool,
): string | undefined {
  if (!activity?.operation) return;
  const { operation, action, connection, skill } = activity;
  if (operation === "mcp_tools")
    return connection
      ? `Checking available tools in ${partTitle("connection", connection)}`
      : "Checking available connections";
  if (operation === "mcp_call" && connection) {
    const name = partTitle("connection", connection);
    return (
      labels.get(`${connection}/${action}`) ??
      (action
        ? `${name} · ${readableName(action.replace(/[.:]/g, " "))}`
        : `Using ${name}`)
    );
  }
  if (operation === "read_skill" || operation === "skill_files") {
    const name =
      skill === "kejtu-development"
        ? "Development"
        : skill && partTitle("skill", skill);
    if (operation === "skill_files")
      return name
        ? `Listing files in the ${name} skill`
        : "Listing skill files";
    return name ? `Reading the ${name} skill` : "Reading skill instructions";
  }
  return labels.get(`${operation}/${action}`) ?? labels.get(operation);
}
