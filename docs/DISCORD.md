# Set up the Prism Discord bot

Use a dedicated bot for Prism Isolator’s Revolution edition and a private Discord server or channel you trust.

## 1. Create your bot

Open the [Discord Developer Portal](https://discord.com/developers/applications), choose **New Application**, give it a name such as **Prism Isolator**, and click **Create**.

In your application, open **Bot**. Under **Token**, click **Reset Token** and confirm. Keep this tab open so you can copy the token in Step 3. Keep it private. Leave the **Privileged Gateway Intents** switches off. If you accidentally share the token, reset it and replace it in Prism. [Discord’s portal setup instructions](https://docs.discord.com/developers/quick-start/getting-started#step-1-creating-an-app)

## 2. Add it to your server

1. Open **Installation** in a separate browser tab. Enable **Guild Install** for server installation. Leave **User Install** off.
2. Under **Install Link**, choose **Discord Provided Link**.
3. Under **Default Install Settings → Guild Install**, select **bot** and **applications.commands**. Add **View Channel**, **Send Messages**, **Embed Links**, and **Attach Files**. Leave **Administrator** off. Save the changes.
4. Copy the link shown under **Install Link** and open it in your browser. Choose **Add to Server**, select a server you can manage, then click **Authorize**.

![Discord Developer Portal showing the two scopes in Guild Install](images/discord-guild-install.png)

*Discord’s example shows the two scopes and one permission. Add all four permissions listed above. Cropped from [Discord’s official screenshot](https://github.com/discord/discord-api-docs/blob/main/images/getting-started-default-install.png), licensed under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).*

## 3. Connect Prism and try it

1. In Discord, open **User Settings → Advanced** and enable **Developer Mode**. Right-click your own profile or name in the server’s member list and choose **Copy User ID**. [Discord’s illustrated User ID instructions](https://support.discord.com/hc/en-us/articles/206346498-Where-can-I-find-my-User-Server-Message-ID)
2. In Prism Manager, open the **Bot** tab. Paste your ID into **User ID** and click **✓** to add yourself under **Authorised users**. Return to the Portal’s **Bot** page, click **Copy** under the token, then paste it into Prism’s **Bot token** field.
3. Switch to **Sessions** to apply the settings. Keep Prism Manager open. In your Discord server channel, run **/status** to see your sessions.

![Prism Isolator 2.2.5 Bot tab showing the empty Bot token and User ID fields, with the tick button](images/discord-prism-bot.png)

*The Prism Isolator 2.2.5 Bot tab before setup.*

Only users you add can control sessions. In **Normal** mode, replies and screenshots are visible to everyone who can see the channel, including any text shown in a screenshot. Use a private channel. **Dev** mode lets you make replies private or turn screenshots off. If Prism reports a connection or setup error, see the [Discord notes in the manual](../MANUAL.md#optional-discord-bot).
