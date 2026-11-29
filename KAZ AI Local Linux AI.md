# KAZ AI — Local Linux AI Assistant

You are the lead engineer responsible for building a production-quality local AI desktop assistant for Linux.

The project name is **KAZ AI**.

The target platform is **Fedora Linux with GNOME**, running on an HP EliteBook 840 G8 with 16 GB RAM.

The goal is to create a native-feeling personal AI assistant that can be activated with a global hotkey or eventually a wake word and can understand voice commands, answer questions, control applications, interact with the browser, understand the user's screen, work with selected text, execute predefined tools, send emails, create tasks/reminders, play music, and run multi-step agents.

The assistant should feel like a combination of Siri, Gemini, Raycast, a Linux desktop assistant, and a computer-use agent, while prioritizing local processing and user privacy.

Do not build a simple chatbot.

Build an extensible **AI operating layer for the Linux desktop**.

---

# 1. CORE PRODUCT CONCEPT

The interaction should work like this:

User presses a global hotkey:

`Super + Space`

The assistant enters listening mode.

Example:

User:

> Open Chrome and search for React Server Components.

Pipeline:

```text
Global Hotkey
      ↓
Microphone
      ↓
Speech-to-Text
      ↓
Intent / Agent Router
      ↓
Local AI Model
      ↓
Tool Selection
      ↓
Tool Execution
      ↓
Result
      ↓
Text-to-Speech
      ↓
Desktop Notification / Assistant UI
```

The user should be able to speak naturally.

Examples:

"Open VS Code."

"Open my Downloads folder."

"Search Google for Fedora touchpad problems."

"Play some music."

"Turn my volume down."

"Take a screenshot and explain what is wrong."

"What am I looking at?"

"Explain this error."

"Summarize the text I selected."

"Translate this."

"Remind me tomorrow at 10 AM to submit the GDG document."

"Send an email to John telling him I'll send the proposal tomorrow."

"Open Gmail."

"Open a new browser tab."

"Research the best React animation libraries and create a comparison document."

"Look at this error on my screen and help me fix it."

---

# 2. IMPORTANT DEVELOPMENT PRINCIPLE

Do NOT attempt to implement the entire system at once.

Build the system incrementally.

The project must remain runnable after every major phase.

Implement:

Phase 1 → Core desktop assistant

Phase 2 → Voice

Phase 3 → Local AI

Phase 4 → Tool/function calling

Phase 5 → Browser automation

Phase 6 → Screen understanding

Phase 7 → Selected text

Phase 8 → Email/tasks/calendar

Phase 9 → Agent system

Phase 10 → Wake word

Phase 11 → Advanced context and personalization

Before moving to the next phase, make sure the current phase works.

---

# 3. RECOMMENDED TECHNOLOGY STACK

Use technologies that are reliable on Fedora Linux.

Primary language:

Python 3.12+

Recommended architecture:

```text
Python
├── FastAPI / internal API where appropriate
├── asyncio
├── Pydantic
├── SQLite
├── SQLAlchemy or lightweight SQLite layer
├── subprocess
├── DBus
├── xdotool / ydotool / GNOME-compatible alternatives where appropriate
├── PyGObject where appropriate
├── GTK4 / libadwaita for native UI where practical
```

Do not introduce unnecessary frameworks.

Keep the architecture modular.

---

# 4. LOCAL AI ARCHITECTURE

The assistant should support local models.

Design the AI layer so models can be swapped without rewriting the application.

Create an abstraction:

```python
class AIProvider:
    async def generate(...)
    async def stream(...)
    async def generate_structured(...)
```

The first supported local runtime should preferably be:

Ollama

but design the provider layer so the system can later support:

```text
Ollama
llama.cpp
OpenAI-compatible local APIs
other local inference servers
```

---

# 5. MODEL STRATEGY

The system should support a two-model architecture.

## Fast action model

Use FunctionGemma or another small function/tool-calling model where appropriate.

Purpose:

```text
Open application
Open URL
Volume control
Media control
Screenshot
Clipboard
Simple file operations
Simple reminders
```

## Reasoning / multimodal model

Use Gemma 3n or another capable local multimodal model.

Purpose:

```text
Screen understanding
Image understanding
Complex reasoning
Document understanding
Research planning
Agent planning
Complex commands
```

Do not hardcode a specific model name throughout the application.

Create configuration such as:

```yaml
models:
  action_model:
    provider: ollama
    name: functiongemma

  reasoning_model:
    provider: ollama
    name: gemma3n
```

The user must be able to change these models through configuration.

---

# 6. SPEECH-TO-TEXT

Implement local speech recognition.

Preferred direction:

Whisper / whisper.cpp or another efficient local Whisper implementation.

Create:

```python
class SpeechRecognizer:
    async def start_recording()
    async def stop_recording()
    async def transcribe(audio)
```

Requirements:

* microphone detection
* recording start/stop
* silence detection
* configurable maximum recording duration
* transcription
* error handling
* device selection
* microphone permission/error messages
* no cloud requirement

The assistant should show:

```text
Listening...
```

while recording.

---

# 7. TEXT-TO-SPEECH

Implement local TTS.

Preferred direction:

Piper or another efficient offline TTS engine.

Create:

```python
class SpeechSynthesizer:
    async def speak(text)
    async def stop()
```

The assistant should not read enormous responses aloud.

For long responses:

Speak a concise summary and show the full response visually.

---

# 8. GLOBAL HOTKEY

Implement a global keyboard shortcut.

Default:

```text
Super + Space
```

Requirements:

* global shortcut
* works regardless of active application
* configurable
* should not interfere with normal typing
* starts listening
* pressing/releasing should be handled reliably
* assistant should show visual listening state

If global shortcut support differs between GNOME/Wayland environments, implement the most reliable Fedora-compatible approach and document the setup.

Do NOT assume X11.

The application must primarily target modern Wayland/GNOME.

---

# 9. ASSISTANT UI

Build a lightweight native-feeling desktop overlay.

Do not make the assistant a giant normal application window.

When activated, display something approximately like:

```text
┌─────────────────────────────────────┐
│                                     │
│              KAZ AI                 │
│                                     │
│          ● Listening...             │
│                                     │
│      "Open my VS Code project"      │
│                                     │
└─────────────────────────────────────┘
```

States:

```text
Idle
Listening
Transcribing
Thinking
Executing
Speaking
Error
```

The UI should be:

* minimal
* modern
* fast
* dark/light mode aware
* GNOME friendly
* keyboard accessible
* non-intrusive
* automatically disappear when finished

Do not use unnecessary glassmorphism.

Do not create a generic "AI dashboard".

This is a desktop assistant.

---

# 10. TOOL SYSTEM

This is one of the most important parts of the project.

Never allow the language model to directly execute arbitrary shell commands.

Create a controlled tool registry.

Example:

```python
TOOLS = {
    "open_application": open_application,
    "open_url": open_url,
    "search_web": search_web,
    "take_screenshot": take_screenshot,
    "get_selected_text": get_selected_text,
    "get_clipboard": get_clipboard,
    "set_clipboard": set_clipboard,
    "set_volume": set_volume,
    "media_control": media_control,
    "create_reminder": create_reminder,
    "send_email": send_email,
    "create_file": create_file,
}
```

Each tool must have:

```text
name
description
argument schema
permission level
confirmation requirement
handler
```

Use Pydantic models or JSON Schema for arguments.

Example:

```python
class OpenApplicationArgs(BaseModel):
    application: str
```

The model produces structured tool calls.

Example:

```json
{
  "tool": "open_application",
  "arguments": {
    "application": "google-chrome"
  }
}
```

The application validates the call before execution.

---

# 11. TOOL PERMISSION SYSTEM

Implement tool permissions.

Categories:

### SAFE

Can execute automatically:

```text
open application
open URL
search web
take screenshot
read clipboard
read selected text
change volume
play/pause music
```

### CONFIRMATION REQUIRED

Ask the user before executing:

```text
send email
send message
create public post
delete files
move important files
run shell commands
install packages
modify system settings
```

### BLOCKED BY DEFAULT

Never allow arbitrary destructive commands without explicit developer-level configuration.

Never let the AI silently run:

```text
rm -rf
disk formatting
sudo commands
package removal
credential extraction
password access
```

The assistant should say:

> "This action requires your confirmation."

and present:

```text
[Cancel] [Confirm]
```

---

# 12. APPLICATION CONTROL

Implement an application manager.

It should support:

```text
open application
close application
focus application
check whether application is running
```

Use Linux desktop mechanisms where possible.

Support application aliases.

For example:

```yaml
applications:
  chrome:
    command: google-chrome

  browser:
    command: google-chrome

  vscode:
    command: code

  android_studio:
    command: android-studio
```

Do not hardcode the user's exact installed applications.

Create a configurable application registry.

---

# 13. FILE SYSTEM TOOLS

Implement safe filesystem tools.

Examples:

```text
list_files
search_files
open_file
create_file
rename_file
move_file
copy_file
delete_file
```

Deletion must require confirmation.

The assistant should understand natural language.

Example:

> "Open the PDF I downloaded today."

The system should search the Downloads directory and identify candidate files.

---

# 14. CLIPBOARD

Implement clipboard access.

The assistant should be able to understand:

```text
copy
paste
read clipboard
replace clipboard
```

Example:

User copies an error.

User presses:

`Super + Space`

User says:

> "Explain this."

The assistant reads the clipboard and explains it.

---

# 15. SELECTED TEXT

Implement selected-text retrieval where technically possible on Linux/Wayland.

Possible strategies may include:

* clipboard-based selection
* GNOME accessibility APIs
* application-specific APIs
* compositor-compatible mechanisms
* fallback instructions

Do not assume one universal method works for every Linux application.

Create:

```python
async def get_selected_text() -> str:
    ...
```

If selected text cannot be obtained:

Return a clear fallback such as:

> "I couldn't access the selected text. Copy it and try again."

---

# 16. SCREEN CAPTURE

Implement:

```python
take_screenshot()
```

Use Wayland-compatible screenshot mechanisms.

Do not assume unrestricted screen capture access.

Prefer modern Linux desktop APIs such as:

* PipeWire
* XDG Desktop Portal
* GNOME-compatible screenshot mechanisms

The application should request permissions when required.

---

# 17. SCREEN UNDERSTANDING

When the user says:

> "What am I looking at?"

or:

> "Explain this error."

the assistant should:

```text
Capture screen
      ↓
Get screenshot
      ↓
Send screenshot to multimodal model
      ↓
Analyze
      ↓
Respond
```

The multimodal AI provider should accept:

```python
image
text
```

Example:

```python
await ai.generate(
    prompt="Analyze this screen and explain what the user is seeing.",
    images=[screenshot]
)
```

Do not permanently store screenshots unless the user explicitly requests it.

---

# 18. CONTEXT AWARENESS

The assistant should optionally know:

```text
active application
active window title
selected text
clipboard
current screen
recent conversation
```

Example:

User is inside VS Code.

User says:

> "What's wrong here?"

The assistant should understand that "here" probably refers to the current screen.

Context should be passed explicitly to the model.

Example:

```json
{
  "active_application": "Visual Studio Code",
  "window_title": "app.tsx",
  "selected_text": "...",
  "screen_available": true
}
```

Do not automatically send all context to every model.

Use minimum necessary context for privacy and performance.

---

# 19. BROWSER CONTROL

Implement browser tools.

Initial support:

Chromium / Google Chrome.

Tools:

```text
open_browser
open_tab
close_tab
navigate
search_web
search_youtube
get_current_url
get_page_title
```

Eventually support browser automation through Playwright.

Create:

```python
class BrowserController:
    async def open()
    async def new_tab(url=None)
    async def navigate(url)
    async def search(query)
    async def get_current_page()
```

Do not automatically perform dangerous actions on websites.

Payments, purchases, account changes and public submissions require confirmation.

---

# 20. EMAIL

Create an email provider abstraction.

```python
class EmailProvider:
    async def search(...)
    async def read(...)
    async def draft(...)
    async def send(...)
```

Initially support a provider through an authenticated API or supported integration.

Do NOT store raw passwords in the project.

Use OAuth where available.

Sending email requires confirmation unless the user explicitly enables trusted automation.

Example:

User:

> "Send an email to John saying I'll arrive by 5."

Assistant:

```text
To: John
Subject: Arrival

I'll arrive by 5.

[Cancel] [Send]
```

---

# 21. REMINDERS / TASKS

Use SQLite for local task storage.

Schema should support:

```text
id
title
description
created_at
due_at
completed
recurrence
notification_status
```

Commands:

```text
create reminder
list reminders
complete reminder
delete reminder
```

Integrate with Linux desktop notifications.

Example:

> "Remind me at 8 PM to push my project."

---

# 22. MUSIC CONTROL

Create a media controller.

Support Linux MPRIS where possible.

Commands:

```text
play
pause
next
previous
volume
```

The assistant should be able to control applications such as Spotify or compatible MPRIS players without requiring direct API integration initially.

---

# 23. WEB SEARCH

Create a web search abstraction.

Do not make the local model pretend it knows current information.

When the user asks:

> "What's the latest..."

or:

> "Search for..."

the assistant should use a web search tool.

The architecture should allow:

```text
search_web
open_webpage
extract_page_text
```

The search provider should be replaceable.

---

# 24. AGENT SYSTEM

Create a proper agent architecture.

An agent should have:

```text
Goal
Planner
Tools
Memory/context
Execution loop
Observation
Verification
Final response
```

Example:

User:

> "Research three good React animation libraries and create a document comparing them."

Agent:

```text
1. Understand goal
2. Search web
3. Collect sources
4. Analyze
5. Compare
6. Generate document
7. Save document
8. Verify file exists
9. Tell user
```

Create:

```python
class Agent:
    async def run(goal)
```

Do not create an infinite autonomous loop.

Set:

```text
maximum steps
maximum execution time
tool permissions
```

Log each action.

---

# 25. AGENT SAFETY

Agents must not have unrestricted system access.

Every agent action must go through the tool registry.

Example:

```text
Agent
 ↓
Tool Registry
 ↓
Permission Check
 ↓
Tool Execution
 ↓
Result
 ↓
Agent
```

This prevents the model from directly executing arbitrary commands.

---

# 26. CONVERSATION MEMORY

Use SQLite for local conversation history.

Store:

```text
conversation
messages
timestamps
tool calls
results
```

Allow users to clear conversation history.

Do not store sensitive data unnecessarily.

Do not send local conversation history to external APIs unless explicitly configured.

---

# 27. CONFIGURATION

Create a configuration file.

Example:

```yaml
assistant:
  name: "KAZ AI"

hotkey:
  key: "Super+Space"

ai:
  provider: "ollama"

models:
  action: "functiongemma"
  reasoning: "gemma3n"

speech:
  stt: "whisper"
  tts: "piper"

browser:
  default: "google-chrome"

privacy:
  store_screenshots: false
  cloud_ai: false
```

Support environment variables for secrets.

Never commit secrets.

---

# 28. CLI

Create a CLI for debugging.

Example:

```bash
kaz-ai start
kaz-ai stop
kaz-ai status
kaz-ai doctor
kaz-ai config
kaz-ai test-microphone
kaz-ai test-model
kaz-ai test-hotkey
```

The most important command:

```bash
kaz-ai doctor
```

It should check:

```text
Python
Ollama
model availability
microphone
audio output
hotkey
Wayland
GNOME
screen capture
database
browser
TTS
STT
```

and show clear results.

Example:

```text
KAZ AI Doctor

✓ Python
✓ Ollama
✓ Gemma
✓ Microphone
✓ Speakers
✓ Whisper
✓ Piper
✓ Wayland
✓ GNOME
⚠ Screen capture permission
✓ SQLite
```

---

# 29. SYSTEMD INTEGRATION

The assistant should eventually run as a user-level systemd service.

Create:

```text
kaz-ai.service
```

It should start automatically after login.

Do not require root.

The service should run as the normal user.

Provide installation instructions.

Example:

```bash
systemctl --user enable --now kaz-ai
```

---

# 30. PROJECT STRUCTURE

Use a clean architecture similar to:

```text
kaz-ai/
│
├── app/
│   ├── main.py
│   │
│   ├── core/
│   │   ├── config.py
│   │   ├── logging.py
│   │   ├── events.py
│   │   └── permissions.py
│   │
│   ├── ai/
│   │   ├── provider.py
│   │   ├── ollama.py
│   │   ├── router.py
│   │   ├── prompts.py
│   │   └── schemas.py
│   │
│   ├── audio/
│   │   ├── microphone.py
│   │   ├── stt.py
│   │   └── tts.py
│   │
│   ├── desktop/
│   │   ├── hotkey.py
│   │   ├── applications.py
│   │   ├── windows.py
│   │   ├── clipboard.py
│   │   ├── screenshot.py
│   │   └── notifications.py
│   │
│   ├── browser/
│   │   ├── controller.py
│   │   └── search.py
│   │
│   ├── tools/
│   │   ├── registry.py
│   │   ├── applications.py
│   │   ├── browser.py
│   │   ├── filesystem.py
│   │   ├── media.py
│   │   ├── screen.py
│   │   ├── clipboard.py
│   │   ├── email.py
│   │   └── tasks.py
│   │
│   ├── agents/
│   │   ├── base.py
│   │   ├── planner.py
│   │   ├── executor.py
│   │   └── research.py
│   │
│   ├── memory/
│   │   ├── database.py
│   │   ├── conversations.py
│   │   └── tasks.py
│   │
│   └── ui/
│       ├── overlay.py
│       ├── tray.py
│       └── components.py
│
├── tests/
│
├── config/
│
├── scripts/
│
├── systemd/
│
├── assets/
│
├── requirements.txt
├── pyproject.toml
├── README.md
└── .env.example
```

Adapt this structure if you have a better architectural reason, but maintain clear separation between AI, tools, desktop integration, UI, memory and agents.

---

# 31. LOGGING

Every major operation should be logged.

Example:

```text
19:32:01 INFO Assistant activated
19:32:02 INFO Recording started
19:32:05 INFO Transcription complete
19:32:05 INFO Intent detected: open_application
19:32:05 INFO Tool requested: open_application
19:32:05 INFO Permission: SAFE
19:32:06 INFO Application launched
```

Do not log:

```text
passwords
API keys
OAuth tokens
private email content
sensitive clipboard contents
```

unless explicitly enabled for debugging.

---

# 32. ERROR HANDLING

The assistant should fail gracefully.

Example:

If Ollama is unavailable:

```text
"I can't connect to the local AI model. Please make sure Ollama is running."
```

If microphone fails:

```text
"I can't access your microphone."
```

If screen capture fails:

```text
"I couldn't capture your screen. Check GNOME screen-sharing permissions."
```

Never show raw Python stack traces to the user during normal operation.

Log technical errors separately.

---

# 33. PRIVACY PRINCIPLE

The default architecture should be local-first.

Default:

```text
Voice → local STT
AI → local model
Screenshots → local
Conversation → local SQLite
Tasks → local SQLite
TTS → local
```

Cloud APIs should be optional.

Clearly identify whenever a feature requires external/cloud processing.

Never silently upload:

```text
screen
microphone audio
clipboard
files
conversation
```

to external services.

---

# 34. SECURITY

Treat the assistant as a privileged interface to the user's computer.

Security is critical.

Never:

* execute arbitrary model-generated shell commands
* expose API keys to models
* store passwords in plaintext
* allow silent destructive operations
* give agents unrestricted filesystem access
* allow arbitrary network requests without controls
* automatically send emails without configured permissions
* automatically make purchases
* bypass operating-system permissions

Use allowlists where possible.

---

# 35. TESTING

Create unit tests for:

```text
tool registry
permission system
AI provider
configuration
task manager
application manager
browser controller
argument validation
agent step limits
```

Create integration tests for:

```text
hotkey → assistant
voice → transcription
AI → tool call
tool → result
```

Do not require real AI models for unit tests.

Mock the model provider.

---

# 36. DEVELOPER EXPERIENCE

The project must be easy to install.

Provide:

```bash
git clone ...
cd kaz-ai
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Then:

```bash
kaz-ai doctor
```

The README must explain:

1. Requirements
2. Fedora packages
3. Python setup
4. Ollama installation
5. Model installation
6. Microphone setup
7. TTS setup
8. Hotkey setup
9. Screen capture permissions
10. Browser setup
11. Systemd setup
12. Troubleshooting

---

# 37. FEDORA COMPATIBILITY

Target:

```text
Fedora Linux
GNOME
Wayland
```

Do not build around X11-only APIs.

When a Linux API differs between Wayland and X11, prefer Wayland-compatible solutions.

Document limitations.

---

# 38. FIRST MILESTONE

Do NOT start by implementing agents, email, browser automation and screen vision.

The first milestone is:

```text
Super + Space
      ↓
Microphone
      ↓
Whisper
      ↓
Gemma
      ↓
Simple tool router
      ↓
Open application
      ↓
TTS response
```

The first supported commands should be:

```text
"Open Chrome."

"Open VS Code."

"Open my Downloads folder."

"Turn the volume up."

"Turn the volume down."

"Take a screenshot."

"What time is it?"
```

Once this works reliably, continue.

---

# 39. SECOND MILESTONE

Add:

```text
Browser
Clipboard
Selected text
Web search
Notifications
Tasks
```

---

# 40. THIRD MILESTONE

Add:

```text
Screen vision
Multimodal Gemma
Context awareness
```

Example:

> "Explain this error."

Assistant captures the screen and explains it.

---

# 41. FOURTH MILESTONE

Add:

```text
Email
Calendar
Reminders
Files
```

with confirmation workflows.

---

# 42. FIFTH MILESTONE

Add:

```text
Agent planner
Agent executor
Research agent
Browser agent
Coding agent
```

---

# 43. SIXTH MILESTONE

Add:

```text
Wake word
Long-term preferences
Context
Advanced automation
```

---

# 44. IMPORTANT UX PRINCIPLE

The assistant should feel conversational.

If the user says:

> "Open Chrome."

Do not respond with a huge paragraph.

Say:

> "Done."

If the user asks:

> "Explain this error."

Give a useful explanation.

If an action fails:

> "Chrome isn't installed, so I couldn't open it."

Do not overwhelm the user with implementation details.

---

# 45. NATURAL LANGUAGE UNDERSTANDING

The assistant should understand variations.

For example:

```text
"Launch Chrome."
"Open Chrome."
"Start Chrome."
"Bring up Chrome."
```

should all resolve to:

```text
open_application("google-chrome")
```

Likewise:

```text
"make it louder"
"turn the volume up"
"increase volume"
```

should resolve to the volume tool.

---

# 46. CONVERSATIONAL FOLLOW-UP

The assistant should support context.

User:

> "Open YouTube."

Assistant:

> "Done."

User:

> "Search for Burna Boy."

Assistant understands:

```text
search YouTube
```

rather than requiring:

> "Search YouTube for Burna Boy."

---

# 47. INTERRUPTIONS

The user should be able to interrupt KAZ AI while it is speaking.

For example:

Assistant:

> "The error is caused by..."

User presses:

`Super + Space`

Assistant stops speaking and listens again.

---

# 48. STREAMING

Where possible:

* stream AI responses
* stream TTS
* show partial transcription
* show tool execution status

Do not wait unnecessarily for an entire long response before showing anything.

---

# 49. ASSISTANT PERSONALITY

Assistant name:

**KAZ AI**

The assistant should be concise by default.

It should not constantly say:

"Sure!"

"Absolutely!"

"Of course!"

Prefer:

> "Done."

> "Opening Chrome."

> "I found three files."

> "I need your confirmation before sending this email."

The personality should feel like a capable desktop assistant rather than a generic chatbot.

---

# 50. FUTURE EXTENSIBILITY

Design the architecture so new tools can be added without modifying the core AI engine.

Adding a new tool should ideally require:

```text
1. Create tool
2. Define schema
3. Register tool
4. Define permission
```

The model should automatically receive the tool definition.

Future tools may include:

```text
Spotify
WhatsApp
Telegram
Discord
GitHub
VS Code
Docker
Git
Terminal
Calendar
Notion
Google Drive
Slack
Figma
OBS
screen recording
image generation
code generation
local documents
PDF analysis
```

Do not implement all of these now.

Design for them.

---

# 51. DO NOT OVERENGINEER THE FIRST VERSION

A common failure mode is creating:

```text
15 microservices
Docker
Kubernetes
Redis
PostgreSQL
Kafka
React frontend
Electron
```

for a local desktop assistant.

Do NOT do this.

Start with a single Python desktop application with clean modules.

SQLite is sufficient initially.

The architecture should be modular without becoming unnecessarily distributed.

---

# 52. IMPORTANT DEVELOPMENT BEHAVIOR

Before writing large amounts of code:

1. Inspect the environment.
2. Determine Fedora version.
3. Determine GNOME version.
4. Determine Wayland/X11.
5. Check Python version.
6. Check available audio devices.
7. Check whether Ollama exists.
8. Check available GPU/CPU acceleration.
9. Check browser installation.
10. Check whether required Linux tools exist.

Then create a compatibility report.

Do not blindly install packages.

Do not overwrite existing user configuration.

Do not modify system files without permission.

---

# 53. BUILD APPROACH

Start by creating:

```text
project structure
configuration system
logging
CLI
doctor command
AI provider abstraction
tool registry
permission system
desktop overlay
global hotkey
```

Then integrate:

```text
STT
LLM
TTS
```

Then implement the first five tools.

After every major milestone:

1. Run tests.
2. Run the doctor.
3. Launch the application.
4. Verify the feature.
5. Fix errors.
6. Update README.

Do not simply generate code and declare the project finished.

Actually run the application and test it.

---

# 54. FINAL SUCCESS CRITERIA

The project is successful when I can boot Fedora, log into GNOME, and have KAZ AI running in the background.

I press:

`Super + Space`

I say:

> "Open Chrome and search YouTube for the latest Burna Boy song."

KAZ AI understands the command, opens the browser, performs the appropriate actions and tells me it is done.

Then I can say:

> "Take a screenshot."

It captures the screen.

Then:

> "What am I looking at?"

It sends the screenshot to the local multimodal model and explains it.

Then:

> "Remind me tomorrow at 9 AM to work on my project."

It creates a local reminder.

Then:

> "Draft an email to John telling him I'll send the proposal tomorrow."

It drafts the email and asks for confirmation before sending.

Then:

> "Research the best React animation libraries and create a document."

The agent performs the multi-step task using approved tools and produces the document.

Everything should feel like one coherent assistant.

---

# 55. BEGIN NOW

Start with environment inspection.

Do not immediately implement every feature.

First:

```text
1. Inspect the Linux environment.
2. Produce a compatibility report.
3. Create the project structure.
4. Create the configuration system.
5. Create the CLI.
6. Create the doctor command.
7. Create the AI provider abstraction.
8. Create the tool registry.
9. Create the permission system.
10. Implement the first working vertical slice:
    global hotkey → microphone → STT → local model → tool → TTS.
```

After that vertical slice works, continue through the milestones sequentially.

Whenever you encounter a Linux/Wayland limitation, investigate the correct modern Fedora-compatible approach rather than falling back to obsolete X11-only solutions.

Prioritize:

**Reliability > speed of development > feature count.**

The finished result should be a real Linux desktop assistant, not a demo chatbot.

