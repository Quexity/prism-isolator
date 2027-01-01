# Prism Isolator 2.2.5-experimental

Linux x86_64 experimental release. Stop sessions and close Prism Manager before updating. The update preserves saved profiles.

## Session client

Normal and Dev use approved Cordial. The legacy client no longer appears in the new-session dialog, viewer, or app library, and saved legacy startup entries are ignored. Existing profiles, installed apps and Revolution’s private compatibility routes are retained.

## Appearance

Dark with Ocean blue is the default; choose System, Light, or Dark and an accent colour in Settings in either mode. Existing appearance preferences are retained. The manager updates immediately. Reopen a viewer to pick up the change. Explicit Light and Dark use Adwaita. Captured content and the private desktop theme are unaffected.

## Manager tabs

The Revolution manager opens on **Sessions**, followed by **Bot**, **Settings**, and **App library**. Leaving Bot or closing the manager applies valid bot setup changes. File pickers and safety confirmations still open when needed.

After first-run Roblox setup succeeds and Cordial opens, Prism offers Quick Sign-in help. A visible viewer shows the notice once. Background sessions leave the help available on their manager card. The illustration shows the actual signed-out Roblox login in an isolated Cordial session, with Quick Sign-in highlighted.

## Discord controls in the Revolution edition

The optional bot offers **/start**, **/stop**, **/restart**, **/config**, **/status**, and **/screenshot**. Session arguments autocomplete. The bot uses Discord embeds and replies directly to commands. Action replies confirm a request, and **/status** shows the current state, available RAM and trial swap estimates, and small previews when enabled. **/screenshot** returns a fresh full-resolution PNG of the running private session, even with the viewer hidden.

1. Create a dedicated bot in the Discord Developer Portal. Invite it to servers you trust with the **bot** and **applications.commands** scopes. Leave privileged intents off.
2. In the **Bot** tab, add each authorised Discord user ID with ✓ or Enter. Enter the bot token in the masked local field and leave the Bot tab to apply. Never paste the token into chat. Clear the token and leave the tab to disconnect and forget it.
3. Only authorized users can run commands in servers the bot joins. Only the requester can use their configuration controls. Direct messages are disabled. Closing Prism Manager disconnects the bot while sessions keep running.

**Normal** posts results in the channel, allows screenshots, and saves the token in the local desktop keyring for reconnecting. Anyone who can see the channel can see posted session names, stats, and images, including sensitive text visible in a screenshot. **Dev** lets you choose private replies, disable screenshots, or use a memory-only connection. Earlier single-server setups stay disconnected until you review the disclosure and close settings with the existing masked token present.

The Bash installer requires **discord.py 2.x** in the manager's system Python for this optional feature. The Revolution Nix package declares it. Keyring reconnect requires an unlocked Secret Service and **secret-tool**. If a keyring is unavailable, use Dev's memory-only option. See the README for package names.

## Revolution startup readiness

When a configured session opens Revolution and sends a startup F-key, Prism waits for that process's hotkey, runtime, and frontend readiness signals. It allows a short settling delay and sends one tap to the verified private Revolution window. With Cordial selected, Prism waits for a verified game window and reports a timeout if none appears. Automatic retries remain disabled because the available signals cannot reliably distinguish an ignored keystroke from a macro that has started.
