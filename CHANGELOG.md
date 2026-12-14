# Changelog

## 0.5.6

Practise with an offline example.

## 0.5.5

- **Added:** `aiify.account_usage.account_usage(provider, account)` reads the subscription usage of one selected account: a saved Codex account through its own login, or the current Claude login through `/usage`. It never starts a model turn, never falls back to another account, and caches each reading for a minute.
- **Added:** the launch controls (`launch-controls.js`) show the selected account's 5-hour and weekly usage, with a Refresh usage button, when the host passes `usage_url`. A reply for a previously selected account is ignored.

## 0.5.4

- **Fixed:** `aiify.prepare check` and `verify` find a bundle's source from the bundle's own project (the nearest folder above it with `pyproject.toml`, `setup.py`, `setup.cfg` or `.git`) instead of from the current folder, so they give the same answer wherever they are run. A new bundle inside its project records the source folder relative to it, so its manifest holds no machine path. Existing bundles need no rebuild.

## 0.5.3

- **Fixed:** a prepared bundle (`aiify_prepared`) loads whatever line endings its files have. Its recorded hashes now ignore CRLF versus LF, so a bundle verified on Windows still loads from a git checkout, archive or sync service that stores the files with LF, and the reverse. Bundles verified with earlier versions keep loading.

## 0.5.2

- **Added:** `Agent(access="app")`, an assistant that can only chat and use the app.
  Each conversation gets the app's operations as MCP tools (`python -m
  aiify.tool_server`, which forwards to the control port) instead of the `aiify`
  shell command. Claude runs with no built-in tools and no settings files; Codex
  runs read-only with its shell, file patch, image, web, browser, plugin, app and
  memory tools switched off and no automatic reviewer; a permission request
  outside the app's tools is refused without asking. Attached text and images are
  sent in the message. Checked with real Claude and Codex: neither could read a
  file, Codex's `exec` has no file or network access, and app actions ran with
  the app's own approval step.
- **Added:** `aiify.ImageFile(path)` for an action's result: an app-only agent is
  shown the image with the tool result, a full-access agent (and the `aiify`
  command) gets its path. Only images the app returns this way are sent.

## 0.5.1

- **Security:** `codex_command` refuses model and effort names that are not plain
  identifiers, and on Windows runs `node codex.js` directly instead of the npm
  `codex.cmd` shim, which cmd.exe re-parsed (a model such as `x&calc` ran a command
  outside the sandbox). When node cannot be found it keeps the shim but refuses any
  argument cmd.exe would reinterpret. `probe_codex_shell` uses the same launcher.

## 0.5.0

- **Changed:** conversations no longer start the MCP servers in the person's own
  Claude or Codex settings, and Claude chats no longer see the person's claude.ai
  connectors (such as Gmail); `Agent(user_mcp=True)` restores both. On the test
  machine this took a Claude conversation from 491 to 354 MB and a Codex one from
  409 to 299 MB. The Claude `/usage` check, app-map and bundle generation never start them.
- Faster: the panel draws a reply and scrolls at most once per frame, and redraws
  only the unfinished paragraph (a 600-piece reply reopens in 0.1 s instead of 7.5 s); the adapter
  starts while the protocol library loads; ending an adapter no longer holds the
  event loop for about a second; New chat clears before the old adapter closes;
  unchanged panel files are answered with 304; the guide is built only for the
  first message; source scans skip `node_modules`, `.git` and similar folders unopened.
- The panel refuses a file over `info.attach_limit` before reading it.
- `evaluate`'s app server stops within 5 s on Windows even after a browser dropped a
  connection (it could wait forever); troubleshooting explains the same fix for hosts.
- Bounded memory: a listener 10,000 events behind gets one `resync` event (the panel
  reconnects and is sent the history); an unanswered permission is refused after 10
  minutes; a tool's output box keeps its latest 20,000 characters.
- Shared panel transport for applications that already own durable task runners.
  Hosts supply existing operations and saved/live events; their queue, approval,
  review and provider-session rules stay in place. No extra agent or server starts.
- Framework-independent access to the shipped panel assets; conversation-bound
  event delivery, per-chat drafts and failed-send recovery in host mode.

## 0.4.3

- Optional shared MessageHub: attributed, persistent messages between assistants
  over their existing control ports and web routes, with linked replies,
  source references, delivery events and repeat-safe sending.
- The shared panel adds Messages when configured. Incoming requests wait for the
  next user turn; messaging never starts another model or grants approval.
- Hosts choose mailbox identities and local storage. Existing integrations
  remain messaging-free unless configured.

- Faster panel startup through deferred provider imports; Windows provider
  processes run without opening a command window.
- Improved shared-host socket cleanup and wrapping for long chat content.

## 0.4.2

- **Added:** shared panel Controls switches for local guidance, shipped app maps,
  verified shortcuts and explicitly permitted web-route actions. Changes apply
  to the next chat and cannot interrupt a running turn or widen permitted paths.
- **Added:** `route_options` for user opt-in with routes off by default, and
  `helper_defaults` for independently configurable startup switches.
- **Added:** `aiify.integration.helper_options` reads strictly typed host options
  and supplied package assets; maps and bundles are never generated at runtime.
- Keep the lowest-token helper defaults: guidance/maps/supplied shortcuts on,
  additional web-route actions off.

## 0.4.1

- **Documentation:** explain developer setup, automatic loading, defaults and
  opt-in controls for guidance search, app maps, prepared actions and web routes.
  Include the setup-to-chat diagram and configuration examples in the README and
  shipped guide, with the same distinctions in public Agent documentation.
- Helper behaviour and defaults are unchanged.

## 0.4.0

- **Changed:** default to local `how` search and automatic discovery of a shipped app map; supplied verified bundles start enabled. Extra web-route actions require `routes=True` or a path list. This matches the lowest-token tested Circadian Workbench configuration.
- **Added:** `Agent(prepared=...)` takes a verified bundle; `set_helpers(prepared=False)` switches it off.
- **Fixed:** an approval answered the moment it was asked no longer hangs the chat.
- **Evaluate:** waits out Claude's 5-hour usage window, and stops a chat that overruns.
- **Prepare:** reads replies with narration around the JSON, tests wrappers with the app's demo data, and wires bundles through `bind(app)`.
- Developer preparation: `python -m aiify.prepare` inspects app source, generates
  missing action wrappers, task guidance and real-backend tests, and records
  verification. `load_prepared` loads verified bundles through the existing action
  registry, retaining destructive-action approvals. The workflow is informed by
  CLI-Anything's methodology.

- `python -m aiify.evaluate tasks.py`: runs the app's tasks through the agent, checks
  each result, and compares runs with and without each discovery helper (routes, the
  `how` search, the app map). `agent.set_helpers(...)` switches helpers off and on.
- aiify.evaluate: a prepared bundle named by PREPARED in the tasks file is compared like
  the other helpers (mix no-prepared); checks can read the page afterwards (run.page);
  --check-tasks tests every check without an agent, using each task's solve().
- Chats the provider never answered (a usage limit) are left out of the pass rates and
  run again by --resume.
- Apps stay reachable from Codex's sandbox: the `aiify` command no longer deletes an
  app's registry file when Windows refuses to let it look at the app's process.
- The agent is given the Python path with forward slashes, so bash runs it; values
  quoted bash-style in PowerShell are cleaned. When the app cannot be reached, the
  agent is told to say so instead of doing the task some other way.
- The agent's command names its own copy of the app (`--app name@pid`), so two open
  copies, or an evaluation running beside the person's copy, are not confused.
- Panel: reasoning streams into one block, Markdown tables render, and the status
  line shows when the agent is working.

## 0.3.0

- The app's web routes become actions (`route.<name>`) with no code: reading routes
  run freely, others ask first. `Agent(routes=...)` narrows or turns this off.
- `aiify how "plain question"`: a local search over actions, routes, pages, page
  commands, controls, every guide topic, the README, app notes and the app map, each
  hit saying how to use it.
- The app map: `python -m aiify.appmap build module:app` has the developer's agent
  read the source and write `aiify_map.md` (screens, how-to tasks, terms); the running
  agent finds it in the package and `check` says when the source has moved on.

## 0.2.0

- Sign in from the panel: when the agent has no subscription login, a "Sign in" card
  runs the vendor's own sign-in in the browser, with no terminal window. The card links
  to the sign-in page and takes the code Claude's page shows, then sends the message
  that was waiting. Neither CLI has to be installed.
- The console button uses the Claude Code or Codex copy the adapter brings when the
  CLI is not installed.
- Without Node.js the panel says so and links to nodejs.org.
- Panel layouts: side (as before), docked (the page makes room), a window that can
  be dragged and resized, and inline in an element the app chooses. The person picks
  side / docked / window in the panel.
- Opacity: thins the panel's background, not its text, so the app shows through.
- `agent.mount(app, inject=True, panel={...})` adds the panel to the app's pages with
  no page edit; `aiify.web.panel_tag()` builds the tag. Options for the accent colour,
  font, starting layout and opacity, and `launcher: none` for apps with their own
  button.

- App context: `When` rules can match what the person typed (`prompt="cost"`, a word
  list, a regex or a function), the model, effort, provider, profile or launch, and
  their text can be a function called for each message with a `Turn` (the text,
  state, settings and launch).
- Launches: `Agent(launches={name: Launch(...)})` gives the app's buttons their own
  way into the assistant, each with its own profile, settings, instructions, rules
  and opening message. Start one with `data-aiify-launch="name"` on any element,
  `aiify.launch(name, data)`, `POST /aiify/api/launch` or `await agent.launch(...)`.
- Hooks: `before_send(turn)` can let a message through, rewrite it, or answer it from
  the app (`Answer`) without asking the agent; `after_reply(turn, reply)` sees each
  reply.
- Suggested prompts as buttons in an empty chat (`suggestions=` on the agent, a
  profile or a launch).
- `lock=` and `limit=` on profiles and launches hide pickers or narrow their values.
- `await agent.ask(prompt, schema=...)`: a one-off question from the app's code in a
  separate conversation, with the reply checked against a JSON Schema or pydantic model.
- Attachments: `agent.attach(...)`, `aiify.attach(...)` and launches with files;
  with `attachments=True` the person can attach, paste or drop files.
- App notes (`notes=True`): kept across chats, read at the start of each, added to by
  the agent when asked to remember something.
- Queued messages (`queue=True`, Tab while the agent answers) and scheduled ones
  (`schedule=True`, "Later").

## 0.1.0

First release.

- `Agent`: one app's embedded agent on the Claude or Codex subscription logged in on the
  machine, through the Agent Client Protocol (ACP) adapters; no API key.
- Three control levels: backend actions (functions, registries, dispatchers), named UI
  commands registered by the page, and an automatic tree of the page's controls.
- Profiles with allow / confirm / deny patterns, instructions, and rules that depend on
  app state. Destructive actions show an approval card first.
- FastAPI mount: a drop-in chat panel (model, effort and mode pickers, console hand-off,
  subscription limit bars, Codex account picker) and a local control port reached with
  the `aiify` command.
- `aiify.context`: the usage guide, shipped with the package.
- `aiify.testing.fake_agent`: a scripted stand-in agent for tests.
