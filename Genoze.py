#   Copyright 2026 Timoh5709 (Timoh de Solarys)
#
#   Licensed under the Apache License, Version 2.0 (the "License");
#   you may not use this file except in compliance with the License.
#   You may obtain a copy of the License at
#
#       http://www.apache.org/licenses/LICENSE-2.0
#
#   Unless required by applicable law or agreed to in writing, software
#   distributed under the License is distributed on an "AS IS" BASIS,
#   WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
#   See the License for the specific language governing permissions and
#   limitations under the License.

import os
import discord
import json
import datetime
import aiofiles
import validators
import aiohttp
import random
import string
from discord import app_commands, ui
from discord.ext import commands, tasks
from dateutil import tz
from random import randint
from dotenv import load_dotenv
load_dotenv()

intents = discord.Intents.default()
intents.messages = True
intents.reactions = True
intents.message_content = True
intents.members = True
bot = commands.Bot(command_prefix='!', intents=intents)

user_dict = {}
admin_list = set()
ban_list = set()
messages_list = []
server_bans = {}
channel_list = {}
custom_account_channel_list = {}
virtual_ids = {}
virtual_ids_idx = 9999999999999999999
validated_users = set()

pending_messages = {}
pending_authors = {}

facts = []
curFact = -1

klipy_api_key = os.getenv("KLIPY_API_TOKEN")

bot_id = 0
thumbsup = "\N{THUMBS UP SIGN}"
lol = "😂"
filler = "\u200b"

def check_member_of(id: int, set: set):
    return id in set

async def get_id_from_username(username, g_msg_title):
    user_id = 0
    if g_msg_title.find("*(compte virtuel)*") > 0:
        for virt_id, virt_acc in virtual_ids.items():
            if virt_acc["name"] == username:
                user_id = int(virt_id)
                break
    else:
        user_id = user_dict[username]

    return user_id

class Report(ui.Modal, title="Formulaire de signalement Genoze"):
    report = ui.TextInput(label="Signalement", style=discord.TextStyle.paragraph, required=True)

    async def on_submit(self, interaction: discord.Interaction):
        message_id = int(self.custom_id)
        message_idx = -1
        for i in range(len(messages_list)):
            if check_member_of(message_id, messages_list[i]["messages_published"]):
                message_idx = i
                break
        
        msg = None

        if message_idx < 0:
            await interaction.response.send_message(content="Une erreur est survenue lors du signalement.", ephemeral=True)
            return

        server = bot.get_guild(messages_list[message_idx]["servers_published"][0]) or await bot.fetch_guild(messages_list[message_idx]["servers_published"][0])
        channel = server.get_channel(channel_list[messages_list[message_idx]["servers_published"][0]]) or await server.fetch_channel(channel_list[messages_list[message_idx]["servers_published"][0]])
        msg = await channel.fetch_message(messages_list[message_idx]["messages_published"][0])

        message = f"# Un nouveau signalement a été fait :\n> Lien vers le message signalé : {msg.jump_url}\n> Personne à l'origine du signalement : {interaction.user.name} ({interaction.user.id})\n> Contenu du signalement : {self.report}"

        for admin_id in admin_list:
            admin = bot.get_user(admin_id) or await bot.fetch_user(admin_id)
            await admin.send(content=message, embed=msg.embeds[0])

        await interaction.response.send_message(content="Votre signalement a bien été envoyé !", ephemeral=True)

class Edit(ui.Modal, title="Modifier le message"):
    def __init__(self, *, timeout = None, custom_id, content: str):
        super().__init__(title= "Modifier le message", timeout=timeout, custom_id=custom_id)

        self.msgContent = ui.TextInput(label="Contenu", style=discord.TextStyle.paragraph, required=True, default=content)
        self.add_item(self.msgContent)

    async def on_submit(self, interaction: discord.Interaction):
        message_id = int(self.custom_id)
        message_idx = -1
        for i in range(len(messages_list)):
            if check_member_of(message_id, messages_list[i]["messages_published"]):
                message_idx = i
                break
        
        msg = None

        if message_idx < 0:
            await interaction.response.send_message(content="Une erreur est survenue lors de la modification du message.", ephemeral=True)
            return

        server = bot.get_guild(messages_list[message_idx]["servers_published"][0]) or await bot.fetch_guild(messages_list[message_idx]["servers_published"][0])
        channel = server.get_channel(channel_list[messages_list[message_idx]["servers_published"][0]]) or await server.fetch_channel(channel_list[messages_list[message_idx]["servers_published"][0]])
        msg = await channel.fetch_message(messages_list[message_idx]["messages_published"][0])
        contents = msg.embeds[0].description.split(f"{filler}\n")
        if len(contents) == 1:
            contents = msg.embeds[0].description.split('---\n')
        old_top_content = contents[0]
        old_response_content = ""
        if len(contents) > 2:
            old_response_content = contents[1] + f"{filler}\n"
        embed = discord.Embed(
            title=msg.embeds[0].title,
            description=f"{old_top_content} *(modifié le {datetime.datetime.now(tz.gettz('Europe/Paris')).strftime('%d/%m/%Y à %H:%M')})*\n{filler}\n{old_response_content}{self.msgContent}",
            color=msg.embeds[0].color,
            timestamp=msg.embeds[0].timestamp
        )
        embed.set_author(name=msg.embeds[0].author.name)
        embed.set_footer(text=msg.embeds[0].footer.text, icon_url=msg.embeds[0].footer.icon_url)
        embed.set_thumbnail(url=msg.embeds[0].thumbnail.url)
        if msg.embeds[0].image.url != None:
            embed.set_image(url=msg.embeds[0].image.url)
        for i in range(len(msg.embeds[0].fields)):
            embed.add_field(name=msg.embeds[0].fields[i].name, value=msg.embeds[0].fields[i].value, inline=msg.embeds[0].fields[i].inline)

        await interaction.response.send_message(content="Votre message a bien été modifié !", ephemeral=True)

        for i, server_id in enumerate(messages_list[message_idx]["servers_published"]):
            channel_id = channel_list.get(server_id)
            server = bot.get_guild(server_id) or await bot.fetch_channel(server_id)
            if server and channel_id:
                channel = server.get_channel(channel_id) or await server.fetch_channel(channel_id)
                try:
                    target_msg = channel.get_partial_message(messages_list[message_idx]["messages_published"][i])
                    await target_msg.edit(embed=embed)
                except discord.HTTPException:
                    pass

class MessageBtns(discord.ui.View):
    @discord.ui.button(label="Signaler", style=discord.ButtonStyle.red)
    async def reportbtn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(Report(custom_id=str(interaction.message.id)))

    @discord.ui.button(label="Supprimer", style=discord.ButtonStyle.gray)
    async def deletebtn(self, interaction: discord.Interaction, button: discord.ui.Button):
        og_name = interaction.message.embeds[0].description.split("-# *")[1].split("*\n")[0]
        og_id = await get_id_from_username(og_name, interaction.message.embeds[0].title)
        if interaction.user.id != og_id and not check_member_of(interaction.user.id, admin_list):
            if og_id > 9999999999999999999:
                og_id = str(og_id)
                pala = 0
                for uid in virtual_ids[og_id]["users"]:
                    if interaction.user.id != uid:
                        pala += 1

                if pala == len(virtual_ids[og_id]["users"]):
                    await interaction.response.send_message(content="Vous ne pouvez pas supprimer un message qui ne vous appartient pas.", ephemeral=True)
                    return
            else:
                await interaction.response.send_message(content="Vous ne pouvez pas supprimer un message qui ne vous appartient pas.", ephemeral=True)
                return
        
        await interaction.response.send_message(content="Supprime le message...", ephemeral=True)
    
        message_idx = -1
        for i in range(len(messages_list)):
            if check_member_of(interaction.message.id, messages_list[i]["messages_published"]):
                message_idx = i
                break

        if message_idx < 0:
            await interaction.response.send_message(content="Une erreur est survenue lors de la suppression.")
            return
        
        for i, server_id in enumerate(messages_list[message_idx]["servers_published"]):
            channel_id = channel_list.get(server_id)
            server = bot.get_guild(server_id) or await bot.fetch_channel(server_id)
            if server and channel_id:
                channel = server.get_channel(channel_id) or await server.fetch_channel(channel_id)
                try:
                    bot_message = channel.get_partial_message(messages_list[message_idx]["messages_published"][i])
                    await bot_message.delete()
                except discord.HTTPException:
                    pass

        messages_list.pop(message_idx)

        async with aiofiles.open("messages.json", "w", encoding="utf-8") as f:
            await f.write(json.dumps(messages_list, indent=4))

        await interaction.edit_original_response(content="Le message a été supprimé.")

    @discord.ui.button(label="Modifier", style=discord.ButtonStyle.blurple)
    async def editbtn(self, interaction: discord.Interaction, button: discord.ui.Button):
        og_name = interaction.message.embeds[0].description.split("-# *")[1].split("*\n")[0]
        og_id = await get_id_from_username(og_name, interaction.message.embeds[0].title)
        if interaction.user.id != og_id and not check_member_of(interaction.user.id, admin_list):
            if og_id > 9999999999999999999:
                og_id = str(og_id)
                pala = 0
                for uid in virtual_ids[og_id]["users"]:
                    if interaction.user.id != uid:
                        pala += 1

                if pala == len(virtual_ids[og_id]["users"]):
                    await interaction.response.send_message(content="Vous ne pouvez pas éditer un message qui ne vous appartient pas.", ephemeral=True)
                    return
            else:
                await interaction.response.send_message(content="Vous ne pouvez pas éditer un message qui ne vous appartient pas.", ephemeral=True)
                return
        
        message_id = interaction.message.id
        message_idx = -1
        for i in range(len(messages_list)):
            if check_member_of(message_id, messages_list[i]["messages_published"]):
                message_idx = i
                break
        
        msg = None

        if message_idx < 0:
            await interaction.response.send_message(f"Une erreur est survenue lors de la modification du message.", ephemeral=True)
            return

        server = bot.get_guild(messages_list[message_idx]["servers_published"][0]) or await bot.fetch_guild(messages_list[message_idx]["servers_published"][0])
        channel = server.get_channel(channel_list[messages_list[message_idx]["servers_published"][0]]) or await server.fetch_channel(channel_list[messages_list[message_idx]["servers_published"][0]])
        msg = await channel.fetch_message(messages_list[message_idx]["messages_published"][0])
        contents = msg.embeds[0].description.split(f"{filler}\n")
        if len(contents) == 1:
            contents = msg.embeds[0].description.split('---\n')
        content = contents[len(contents) - 1]

        await interaction.response.send_modal(Edit(custom_id=str(interaction.message.id), content=content))

class DataBtn(discord.ui.View):
    @discord.ui.button(label="J'accepte", style=discord.ButtonStyle.gray)
    async def delete_data(self, interaction: discord.Interaction, button: discord.ui.Button):
        global user_dict
        await interaction.response.send_message("Vos données vont bien être effacées.", ephemeral=True)

        uid = interaction.user.id
        random_new_username = f"deleted_{''.join(random.choices(string.ascii_lowercase + string.digits, k=8))}"
        random_new_uid = randint(9999999999999990001, 9999999999999999999)

        if check_member_of(uid, user_dict.values()):
            async with aiofiles.open("user_dict.txt", "w", encoding="utf-8") as f:
                new_user_dict = {}
                for user_name, user_id in user_dict.items():
                    if user_id == uid:
                        new_user_dict[random_new_username] = random_new_uid
                        await f.write(f"{random_new_username}/{random_new_uid}\n")
                    else:
                        new_user_dict[user_name] = user_id
                        await f.write(f"{user_name}/{user_id}\n")
                user_dict = new_user_dict

        for message_id in range(len(messages_list)):
            msg_elmt = messages_list[message_id]
            if msg_elmt["author_id"] == uid:
                messages_list[message_id]["author_id"] = random_new_uid
                server = bot.get_guild(msg_elmt["servers_published"][0]) or await bot.fetch_guild(msg_elmt["servers_published"][0])
                channel = server.get_channel(channel_list[msg_elmt["servers_published"][0]]) or await server.fetch_channel(channel_list[msg_elmt["servers_published"][0]])
                msg = await channel.fetch_message(msg_elmt["messages_published"][0])
                contents = msg.embeds[0].description.split(f"{filler}\n")
                if len(contents) == 1:
                    contents = msg.embeds[0].description.split('---\n')
                old_response_content = contents[len(contents) - 1]
                if len(contents) > 2:
                    old_response_content = contents[1] + f"{filler}\n" + contents[2]
                embed = discord.Embed(
                    title=random_new_username,
                    description=f"-# *{random_new_username}*\n{filler}\n{old_response_content}",
                    color=msg.embeds[0].color,
                    timestamp=msg.embeds[0].timestamp
                )
                embed.set_author(name=msg.embeds[0].author.name)
                embed.set_footer(text=msg.embeds[0].footer.text, icon_url=msg.embeds[0].footer.icon_url)
                embed.set_thumbnail(url="https://cdn.discordapp.com/avatars/1479885378985918515/f6bdd5d22531f2b6a3ac5c4c3525a97b.png?size=1024")
                if msg.embeds[0].image.url != None:
                    embed.set_image(url=msg.embeds[0].image.url)
                for i in range(len(msg.embeds[0].fields)):
                    embed.add_field(name=msg.embeds[0].fields[i].name, value=msg.embeds[0].fields[i].value, inline=msg.embeds[0].fields[i].inline)

                for i, server_id in enumerate(msg_elmt["servers_published"]):
                            channel_id = channel_list.get(server_id)
                            server = bot.get_guild(server_id) or await bot.fetch_channel(server_id)
                            if server and channel_id:
                                channel = server.get_channel(channel_id) or await server.fetch_channel(channel_id)
                                try:
                                    target_msg = channel.get_partial_message(msg_elmt["messages_published"][i])
                                    await target_msg.edit(embed=embed)
                                except discord.HTTPException:
                                    pass

        async with aiofiles.open("messages.json", "w", encoding="utf-8") as f:
            await f.write(json.dumps(messages_list, indent=4))

        for va_id, va in virtual_ids.items():
            if check_member_of(uid, va["users"]):
                virtual_ids[va_id]["users"].remove(uid)

        async with aiofiles.open("virtual_ids.json", "w", encoding="utf-8") as f:
            await f.write(json.dumps(virtual_ids, indent=4))

        await interaction.edit_original_response(content=f"Merci d'avoir utilisé Genoze, vous êtes désormais {random_new_username} pour le bot.")


class RulesBtn(discord.ui.View):
    @discord.ui.button(label="J'accepte", style=discord.ButtonStyle.gray)
    async def privacy_accepted(self, interaction: discord.Interaction, button: discord.ui.Button):
        targeted_user = int(interaction.message.content.split("||")[1].split("||")[0])

        if interaction.user.id == targeted_user:
            validated_users.add(interaction.user.id)
            message = pending_messages.get(interaction.user.id)
            author = pending_authors.get(interaction.user.id)

            async with aiofiles.open("validated.txt", "a", encoding="utf-8") as f:
                await f.write(f"{interaction.user.id}\n")

            if isinstance(message, discord.Message):
                await interaction.response.send_message("Merci d'avoir accepté notre politique de confidentialité et nos conditions générales d'utilisation, votre message va être transféré.", ephemeral=True)
                await interaction.message.delete()
                await messagefn(message, author)
            else:
                user_dict[interaction.user.name] = interaction.user.id
                async with aiofiles.open("user_dict.txt", "a", encoding="utf-8") as f:
                    await f.write(f"{interaction.user.name}/{interaction.user.id}\n")
                contents_va = interaction.message.content.split("++")
                va_id = ""
                if len(contents_va) == 2:
                    va_id = contents_va[1]
                    if check_member_of(va_id, virtual_ids.keys()):
                        virtual_ids[va_id]["users"].append(interaction.user.id)
                        
                        async with aiofiles.open("virtual_ids.json", "w", encoding="utf-8") as f:
                            await f.write(json.dumps(virtual_ids, indent=4))
                        await interaction.response.send_message("Merci d'avoir accepté notre politique de confidentialité et nos conditions générales d'utilisation, vous avez été ajouté au compte virtuel.", ephemeral=True)
                    else:
                        await interaction.response.send_message("Merci d'avoir accepté notre politique de confidentialité et nos conditions générales d'utilisation, une erreur est cependant survenue lors de votre ajout au compte virtuel.", ephemeral=True)
                else:
                    await interaction.response.send_message("Merci d'avoir accepté notre politique de confidentialité et nos conditions générales d'utilisation, vous figurez désormais dans la base de données de Genoze.", ephemeral=True)
                try:
                    await interaction.message.delete()
                except discord.errors.NotFound:
                    pass
        else:
            await interaction.response.send_message("Vous ne pouvez pas accepter pour quelqu'un d'autre !", ephemeral=True)

@bot.event
async def on_ready():
    global server_bans, messages_list, facts, custom_account_channel_list, virtual_ids, virtual_ids_idx, validated_users, bot_id
    await bot.tree.sync()

    bot_id = bot.user.id

    if os.path.exists("admin_list.txt"):
        async with aiofiles.open("admin_list.txt", "r", encoding="utf-8") as f:
            content = await f.read()
            for ligne in content.splitlines():
                if ligne.strip():
                    admin_list.add(int(ligne.strip()))

    if os.path.exists("channels.txt"):
        async with aiofiles.open("channels.txt", "r", encoding="utf-8") as f:
            content = await f.read()
            for i in content.splitlines():
                if "/" in i:
                    k, v = i.split("/")
                    channel_list[int(k)] = int(v)

    if os.path.exists("ban_list.txt"):
        async with aiofiles.open("ban_list.txt", "r", encoding="utf-8") as f:
            content = await f.read()
            for ligne in content.splitlines():
                if ligne.strip():
                    ban_list.add(int(ligne.strip()))

    if os.path.exists("server_bans.json"):
        async with aiofiles.open("server_bans.json", "r", encoding="utf-8") as f:
            server_bans = json.loads(await f.read())

    if os.path.exists("messages.json"):
        async with aiofiles.open("messages.json", "r", encoding="utf-8") as f:
            messages_list = json.loads(await f.read())
    
    if os.path.exists("facts.txt"):
        async with aiofiles.open("facts.txt", "r", encoding="UTF-8") as f:
            content = await f.read()
            facts = content.splitlines()

    if os.path.exists("custom_account_channels.json"):
        async with aiofiles.open("custom_account_channels.json", "r", encoding="utf-8") as f:
            custom_account_channel_list = json.loads(await f.read())
                    
    if os.path.exists("virtual_ids.json"):
        async with aiofiles.open("virtual_ids.json", "r", encoding="utf-8") as f:
            virtual_ids = json.loads(await f.read())

    if len(virtual_ids.keys()) > 0:
        virtual_ids_idx = int(sorted(virtual_ids.keys())[-1])

    if os.path.exists("user_dict.txt"):
        async with aiofiles.open("user_dict.txt", "r", encoding="utf-8") as f:
            content = await f.read()
            for i in content.splitlines():
                if "/" in i:
                    k, v = i.split("/")
                    user_dict[k] = int(v)
    else:
        for msg in messages_list:
            author_id = msg["author_id"]
            if author_id <= 9999999999999990000 and not check_member_of(author_id, user_dict.values()):
                user = bot.get_user(author_id) or await bot.fetch_user(author_id)
                user_dict[user.name] = author_id
                async with aiofiles.open("user_dict.txt", "a", encoding="utf-8") as f:
                    await f.write(f"{user.name}/{author_id}\n")

    if os.path.exists("validated.txt"):
        async with aiofiles.open("validated.txt", "r", encoding="utf-8") as f:
            content = await f.read()
            for ligne in content.splitlines():
                if ligne.strip():
                    validated_users.add(int(ligne.strip()))

    if not update_status.is_running():
        update_status.start()

    print(f'Bot connecté en tant que {bot.user}')

@tasks.loop(minutes=5)
async def update_status():
    global curFact
    if not facts:
        update_status.stop()
        return
    randomFact = randint(0, len(facts) - 1)
    while randomFact == curFact:
        randomFact = randint(0, len(facts) - 1)
    curFact = randomFact
    
    await bot.change_presence(status=discord.Status.online, activity=discord.Activity(type=discord.ActivityType.watching, name=facts[curFact]))

@bot.tree.command(name="ping", description="Pong !")
async def ping(interaction: discord.Interaction):
    await interaction.response.send_message("PONG !")

@bot.tree.command(name="help", description="Tu veux de l'aide avec Genoze ?")
async def help(interaction: discord.Interaction):
    embed = discord.Embed(
        title="Aide pour Genoze",
        description="-# [ADMIN GENOZE] : Il s'agit d'une commande que seuls les administrateurs Genoze peuvent utiliser.\n-# [ADMIN SERV] : Il ss'agit d'une commande réservée aux administrateurs des serveurs.\n\nVoici la liste des commandes disponibles :",
        color=discord.Color.from_rgb(7, 106, 68)
    )
   
    embed.add_field(name="/help", value="Vous donne ce message.", inline=False)
    embed.add_field(name="/ping", value="Permet de tester la présence du bot.", inline=False)
    embed.add_field(name="/leaderboard max_id:[Rang maximal du leaderboard]", value="Donne le classement des likes et des lol.", inline=False)
    embed.add_field(name="/edit_message message_id:[L'identifiant du message à modifier]", value="Modifie un message.", inline=False)
    embed.add_field(name="/delete_message message_id:[L'identifiant du message à supprimer]", value="Supprime un message.", inline=False)
    embed.add_field(name="/report message_id:[L'identifiant du message à signaler]", value="Signale un message.", inline=False)
    embed.add_field(name="/add_bot", value="Vous donne un lien permettant d'ajouter Genoze sur votre serveur. Il vous faudra un administrateur de Genoze pour installer le bot.", inline=False)
    embed.add_field(name="/rules", value="Vous donne les conditions générales d'utilisation.", inline=False)
    embed.add_field(name="/privacy", value="Vous donne la politique de confidentialité de Genoze.", inline=False)
    embed.add_field(name="/my_data", value="Vous donne l'ensemble des données conservées par Genoze.", inline=False)
    embed.add_field(name="/delete_my_data", value="Supprime ou anonymise toutes vos données personnelles supprimables.", inline=False)
    embed.add_field(name="[ADMIN GENOZE] /register_channel (channel:[Salon à enregistrer])", value="Enregistre un salon Genoze.", inline=False)
    embed.add_field(name="[ADMIN GENOZE] /unregister_channel (server_id:[Le serveur à supprimer])", value="Supprime un salon Genoze.", inline=False)
    embed.add_field(name="[ADMIN GENOZE] /ban user:[L'utilisateur à bannir]", value="Bannit un utilisateur de Genoze.", inline=False)
    embed.add_field(name="[ADMIN GENOZE] /unban user:[L'utilisateur à débannir]", value="Débannit un utilisateur de Genoze.", inline=False)
    embed.add_field(name="[ADMIN GENOZE] /op user:[L'utilisateur à rendre administrateur]", value="Rend un utilisateur administrateur.", inline=False)
    embed.add_field(name="[ADMIN GENOZE] /deop user:[L'utilisateur à dérank]", value="Enlève le rang d'administrateur à un utilisateur.", inline=False)
    embed.add_field(name="[ADMIN SERV] /guild_ban user:[L'utilisateur à bannir]", value="Bannit localement un utilisateur.", inline=False)
    embed.add_field(name="[ADMIN SERV] /guild_unban user:[L'utilisateur à débannir]", value="Débannit un utilisateur banni localement.", inline=False)
    embed.add_field(name="[ADMIN SERV] /register_virtual_account name:[Le nom du compte virtuel] pp_url:[Le lien vers la photo de profil] (channel:[Le salon où enregistrer])", value="Crée un compte virtuel.", inline=False)
    embed.add_field(name="[ADMIN SERV] /unregister_virtual_account virtual_id:[L'identifiant du compte virtuel]", value="Supprime le compte virtuel.", inline=False)
    embed.add_field(name="[MEMBRE COMPTE VIRTUEL/ADMIN SERV] /add_va_member user:[L'utilisateur à ajouter] virtual_id:[L'identifiant du compte virtuel]", value="Ajoute un membre au compte virtuel.", inline=False)
    embed.add_field(name="[MEMBRE COMPTE VIRTUEL/ADMIN SERV] /remove_va_member user:[L'utilisateur à retirer] virtual_id:[L'identifiant du compte virtuel]", value="Retire un membre au compte virtuel.", inline=False)
   
    embed.set_footer(text="Version : 0.5.1\nSi vous voulez contribuer au développement de Genoze, contactez Timoh de Solarys.")
   
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="rules", description="Affiche les conditions générales d'utilisation.")
async def rules(interaction: discord.Interaction):
    Timoh = bot.get_user(781224979919274014) or await bot.fetch_user(781224979919274014)
    embed = discord.Embed(
        title="Conditions générales d'utilisation",
        description=f"## 1. Objet du service :\nGenoze est un bot Discord développé et administré par **Timoh de Solarys** *(identifiant discord : timoh5709/781224979919274014) ({Timoh.mention})*. Il permet notamment de relayer des messages entre les salons enregistrés de plusieurs serveurs Discord, de gérer des comptes virtuels, d'afficher un classement basé sur les réactions *(`Likes` et `Lol`)*, de modifier ou supprimer ses messages relayés et de signaler des contenus aux administrateurs.\n## 2. Acceptation et mises à jour des textes :\nL'utilisation des fonctionnalités de Genoze **implique l'acceptation des présentes CGU** *(Conditions Générales d'Utilisation)* **ainsi que de la politique de confidentialité** *(`/privacy`)*. À chaque mise à jour des CGU ou de la politique de confidentialité, la liste des validations enregistrées *(`validated.txt`)* est réinitialisée : les **utilisateurs seront alors invités à valider à nouveau les textes en vigueur avant de poursuivre l'utilisation des fonctionnalités soumises à acceptation**. En cas de refus ou de retrait d'acceptation *(notamment via `/delete_my_data`)*, l'accès aux fonctionnalités nécessitant l'enregistrement de données peut être limité ou interrompu.\n## 3. Règles de conduite et contenus interdits :\nEn utilisant Genoze, vous vous engagez à **respecter les lois en vigueur ainsi que la Politique et les Conditions d'utilisation ainsi que la Charte d'utilisation de la communauté de Discord**. Il est strictement interdit d'utiliser le bot pour :\n- Publier, relayer ou divulguer des **informations personnelles ou privées sans consentement** *(adresse, numéro de téléphone, coordonnées réelles, documents d'identité, informations privées d'un tiers)* ;\n- Publier ou relayer des **contenus illicites, haineux, menaçants, diffamatoires, harcelants ou portant atteinte aux droits d'autrui** *(droits d'auteur, droit à l'image, vie privée)* ;\n- Envoyer **du spam, du flood, des liens malveillants ou des contenus abusifs vers d'autres serveurs** ;\n- **Usurper l'identité d'autrui, contourner un bannissement ou détourner le système de comptes virtuels ou de signalement** *(`/report`)* ;\n- **Tenter d'exploiter, perturber ou surcharger le bot ou son infrastructure**.\n## 4. Comptes virtuels et responsabilité :\nLes comptes virtuels permettent de publier sous une identité dédiée gérée par un ou plusieurs membres autorisés. **Les utilisateurs et administrateurs de serveurs restent responsables de l'usage fait des comptes virtuels, des salons enregistrés et des messages, images, liens ou fichiers transmis via Genoze**.\n## 5. Modération, législation des micronations et sanctions :\nPour préserver le bon fonctionnement et la sécurité du réseau Genoze, **les administrateurs Genoze peuvent restreindre ou suspendre l'accès d'un utilisateur** *(`/ban` et `/unban`)* ou **retirer l'enregistrement d'un salon/serveur** *(`/unregister_channel`)*. Les bannissements locaux *(`/guild_ban` et `/guild_unban`)* **relèvent des administrateurs/autorités des serveurs et sont appliqués et gérés en fonction de la législation locale propre aux micronations** où le bot est présent. Les signalements peuvent être examinés par les administrateurs Genoze.\n## 6. Disponibilité, services tiers et évolutions :\n**Genoze est fourni gratuitement et \"en l'état\", sans garantie de disponibilité ininterrompue, d'absence d'erreurs ou de conservation perpétuelle des messages relayés**. Certaines fonctionnalités reposent sur des services tiers *(notamment Discord et Klipy)* soumis à leurs **propres limites et conditions**. Les CGU et la politique de confidentialité peuvent être mises à jour à tout moment ; **chaque mise à jour entraîne une nouvelle demande de validation auprès des utilisateurs**.\n## 7. Données personnelles et contact :\nPour consulter la politique de confidentialité, voir vos données enregistrées ou demander leur suppression/anonymisation, utilisez respectivement `/privacy`, `/my_data` et `/delete_my_data`, ou contactez l'administrateur principal : {Timoh.mention}.",
        color=discord.Color.from_rgb(7, 106, 68)
    )

    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="privacy", description="Tu veux savoir comment est géré les données de Genoze ?")
async def privacy(interaction: discord.Interaction):
    Timoh = bot.get_user(781224979919274014) or await bot.fetch_user(781224979919274014)
    embed = discord.Embed(
        title="Politique de confidentialité",
        description=f"## 1. Responsable du traitement et contact :\nGenoze est développé et administré par **Timoh de Solarys** *(identifiant discord : timoh5709/781224979919274014) ({Timoh.mention})*.\n## 2. Données collectées :\nLorsque vous utilisez Genoze, le bot Discord peut traiter :\n- Votre **identifiant Discord**, votre **nom d'utilisateur**, votre **pseudo affiché** *(en fonction du serveur d'où vous envoyez un message)* et l'**URL de votre avatar**. Ceci est utilisé pour relayer vos messages ou tenir à jour l'index des utilisateurs.\n- Les **métadonnées de vos messages relayés** : les **identifiants des salons, des serveurs** où ils sont publiés par le bot, les **identifiants des messages publiés**, les **compteurs de réactions** pour le classement.\n- Votre **appartenance à un compte virtuel** le cas échéant : l'**identifiant virtuel**, le **nom**, la **photo de profil** et la **liste des membres autorisés**.\n- Les **données de modération** : les **bannissements globaux ou par serveur** et le **statut d'administrateur**. Ainsi que le **contenu et l'auteur d'un signalement** lorsqu'un message est signalé aux administrateurs (avec le message signalé et un lien de redirection).\n- Les **requêtes externes vers l'API Klipy** lorsque vous envoyez un lien de GIF Klipy.\nLorsque vous demandez l'ajout de Genoze sur votre serveur, le bot Discord peut traiter :\n- Les **identifiants du serveur et du salon** utilisés pour relayer les messages.\n- Les **métadonnées du serveur** : le **nom du serveur Discord** et la **photo de profil du serveur Discord**.\n## 3. Finalités :\nCes données servent uniquement à faire fonctionner le **relai inter-serveurs**, l'**affichage des messages**, la **gestion des messages** envoyés *(modification/suppression)*, les **comptes virtuels**, le **classement**, la **modération et la sécurité du service**. Elles ne sont **ni vendues ni utilisées à des fins publicitaires**. Vous pouvez à tout moment consulter la manière dont ce bot fonctionne sur Github [ici](https://github.com/Principaute-de-Solarys/Genoze).\n## 4. Conservation et sécurité :\nLes données sont conservées **sur un serveur personnel**, tant que le **service est actif** ou jusqu'à **votre demande d'effacement**, sous réserve des **obligations ou besoins légitimes liés à la modération et à la sécurité**. L'accès aux fichiers du bot est **restreint aux administrateurs habilités**.\n## 5. Vos droits RGPD :\nVous disposez d'un **droit d'accès, de rectification, d'effacement et d'opposition/limitation** selon votre situation :\n- Consulter vos données : `/my_data` ;\n- Supprimer vos données : `/delete_my_data` ;\n- Contacter l'administrateur principal : {Timoh.mention}.",
        color=discord.Color.from_rgb(7, 106, 68)
    )

    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="my_data", description="Tu veux savoir quelles données sont stockées sur le serveur ?")
async def my_data(interaction: discord.Interaction):
    await interaction.response.send_message("Vos données sont en train d'être récupérées...", ephemeral=True)

    embed = discord.Embed(
        title="Vos données enregistrées par Genoze",
        description=f"Voici toutes les informations enregistrées par Genoze, toute information décrite comme \"supprimable\" peut être supprimée ou anonymisée par la commande `/delete_my_data`",
        color=discord.Color.from_rgb(7, 106, 68)
    )

    uid = interaction.user.id
    isUserRegistered = check_member_of(uid, user_dict.values())
    username_registered = ""
    if isUserRegistered:
        for username, id in user_dict.items():
            if id == uid:
                username_registered = username
                break
    isAdmin = check_member_of(uid, admin_list)
    isBanned = check_member_of(uid, ban_list)
    guildBanned = []
    guildBannedStr = ""
    if check_member_of(str(uid), server_bans.keys()):
        guildBanned = server_bans[str(uid)]
        for guild_id in range(len(guildBanned)):
            guild = bot.get_guild(guildBanned[guild_id]) or await bot.fetch_guild(guildBanned[guild_id])
            if guild_id == 0:
                guildBannedStr = guild.name
            else:
                guildBannedStr += f", {guild.name}"

        guildBannedStr += "."
    sentMessages = 0
    for msg in messages_list:
        if msg["author_id"] == uid:
            sentMessages += 1
    vaMemberOf = []
    vaMemberOfStr = ""
    vaId = 0
    for _, va in virtual_ids.items():
        if check_member_of(uid, va["users"]):
            vaMemberOf.append(va["name"])
            if vaId == 0:
                vaMemberOfStr += va["name"]
            else:
                vaMemberOfStr += f", {va['name']}"
            vaId += 1
    isIdSaved = isUserRegistered or isAdmin or isBanned or len(guildBanned) > 0 or sentMessages > 0 or len(vaMemberOf) > 0

    if isIdSaved:
        embed.add_field(name="Identifiant Discord (supprimable si vous n'avez pas été banni.e)", value=f"Sauvegardé (explication : vous avez intéragi avec le service) : {uid}", inline=False)
    else:
        embed.add_field(name="Identifiant Discord (supprimable si vous n'avez pas été banni.e)", value=f"Non sauvegardé", inline=False)

    if isUserRegistered:
        embed.add_field(name="Index utilisateur (supprimable)", value=f"Sauvegardé (explication : vous avez envoyé un message) : {username_registered}", inline=False)
    else:
        embed.add_field(name="Index utilisateur (supprimable)", value=f"Non sauvegardé", inline=False)

    if sentMessages > 0:
        embed.add_field(name="Messages relayés enregistrés (supprimable)", value=f"Nombre de messages sauvegardés de vous : {sentMessages}", inline=False)
    else:
        embed.add_field(name="Messages relayés enregistrés (supprimable)", value=f"Nombre de messages sauvegardés de vous : {sentMessages}", inline=False)

    if len(vaMemberOf) > 0:
        embed.add_field(name="Comptes virtuels associés à votre compte (supprimable)", value=f"Liste des comptes virtuels dont vous êtes membre (explication : vous avez été ajouté.e ou vous avez créé un compte virtuel) : {vaMemberOfStr}", inline=False)
    else:
        embed.add_field(name="Comptes virtuels associés à votre compte (supprimable)", value=f"Liste des comptes virtuels dont vous êtes membre : Aucun", inline=False)

    if isBanned:
        embed.add_field(name="Bannissement global", value=f"Banni.e", inline=False)
    else:
        embed.add_field(name="Bannissement global", value=f"Non banni.e", inline=False)
    
    if len(guildBanned) > 0:
        embed.add_field(name="Bannissements serveur", value=f"Liste des serveurs où vous avez été banni.e : {guildBannedStr}", inline=False)
    else:
        embed.add_field(name="Bannissements serveur", value=f"Liste des serveurs où vous avez été banni.e : Aucun", inline=False)

    embed.add_field(name="Rôle administrateur Genoze", value=isAdmin and "Oui" or "Non", inline=False)

    await interaction.edit_original_response(content="", embed=embed)

@bot.tree.command(name="delete_my_data", description="Supprime ou anonymise toutes vos données personnelles supprimables.")
async def delete_my_data(interaction: discord.Interaction):
    await interaction.response.send_message("En appuyant sur le bouton \"J'accepte\", vous comprenez que la suppression/anonymisation de vos données personnelles est irreversible et que vous ne pourrez pas les réobtenir.", view=DataBtn(), ephemeral=True)

@bot.tree.command(name="add_bot", description="Obtiens un lien pour ajouter Genoze. Contacter un admin Genoze !")
async def add_bot(interaction: discord.Interaction):
    embed = discord.Embed(
        title="Ajoute Genoze",
        description="Clique sur le lien ci-dessous pour ajouter le bot à ton serveur Discord.",
        color=discord.Color.from_rgb(7, 106, 68)
    )
    embed.add_field(
        name="Lien d'invitation",
        value="[Ajouter Genoze](https://discord.com/oauth2/authorize?client_id=1479885378985918515)",
        inline=False
    )
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="leaderboard", description="Fait un classement des 5 premières personnes ayant le plus de réactions.")
@app_commands.describe(max_id="Rang maximal du leaderboard.")
async def leaderboardfn(interaction: discord.Interaction, max_id: int = 5):
    await interaction.response.send_message("Charge les données du leaderboard...")

    embed = discord.Embed(
        title="Classement Genoze",
        description="## Par utilisateurs :\n### Likes :\n",
        color=discord.Color.from_rgb(7, 106, 68)
    )
    
    likesLeaderboard = {}
    lolLeaderboard = {}
    posidx = 1
    posUserLikes = 0
    posUserLol = 0

    likesLeaderboard_msg = {}
    lolLeaderboard_msg = {}
    max_id_msg = max_id
    
    if len(messages_list) < max_id_msg:
        max_id_msg = len(messages_list)

    server_id = interaction.guild_id
    server = bot.get_guild(server_id) or await bot.fetch_guild(server_id)
    channel = server.get_channel(channel_list[server_id]) or await server.fetch_channel(channel_list[server_id])
    message_id_pos = list(channel_list.keys()).index(server_id)

    for msg in messages_list:
        if likesLeaderboard.get(msg["author_id"]) == None:
            likesLeaderboard[msg["author_id"]] = msg["likes"]
        else:
            likesLeaderboard[msg["author_id"]] = likesLeaderboard[msg["author_id"]] + msg["likes"]
        if lolLeaderboard.get(msg["author_id"]) == None:
            lolLeaderboard[msg["author_id"]] = msg["lol"]
        else:
            lolLeaderboard[msg["author_id"]] = lolLeaderboard[msg["author_id"]] + msg["lol"]
        if message_id_pos >= len(msg["servers_published"]):
            continue
        message = channel.get_partial_message(msg["messages_published"][message_id_pos])
        likesLeaderboard_msg[message.jump_url] = msg["likes"]
        lolLeaderboard_msg[message.jump_url] = msg["lol"]

    
    if len(likesLeaderboard) < max_id or len(lolLeaderboard) < max_id:
        max_id = ((len(likesLeaderboard) < len(lolLeaderboard)) and len(likesLeaderboard)) or len(lolLeaderboard)

    likesLeaderboard = dict(sorted(likesLeaderboard.items(), key=lambda item: item[1], reverse=True))
    lolLeaderboard = dict(sorted(lolLeaderboard.items(), key=lambda item: item[1], reverse=True))
    likesLeaderboard_msg = dict(sorted(likesLeaderboard_msg.items(), key=lambda item: item[1], reverse=True))
    lolLeaderboard_msg = dict(sorted(lolLeaderboard_msg.items(), key=lambda item: item[1], reverse=True))

    for k, v in likesLeaderboard.items():
        if k > 9999999999999999999:
            if virtual_ids.get(str(k)):
                curUser = virtual_ids[str(k)]["name"]
            else:
                curUser = f"deleted_{k}"
        elif k > 9999999999999990000:
            for name, id in user_dict.items():
                if id == k:
                    curUser = name
                    break
        else:
            curUser = bot.get_user(k) or await bot.fetch_user(k)
        if k > 9999999999999999999:
            embed.description = f"{embed.description}{posidx}. {curUser} (compte virtuel) : {v} likes\n"
        elif k > 9999999999999990000:
            embed.description = f"{embed.description}{posidx}. {curUser} (ancien compte Genoze) : {v} likes\n"
        elif k == interaction.user.id and curUser:
            embed.description = f"{embed.description}{posidx}. **{curUser.mention} (vous) : {v} likes**\n"
            posUserLikes = posidx
        elif posidx <= max_id and curUser:
            embed.description = f"{embed.description}{posidx}. {curUser.mention} : {v} likes\n"
        elif posidx <= max_id and not curUser:
            embed.description = f"{embed.description}{posidx}. {k} : {v} likes\n"
        elif posidx == max_id + 1:
            embed.description = f"{embed.description}\n"

        posidx += 1

        if posidx > max_id and (posUserLikes != 0 or not check_member_of(interaction.user.id, likesLeaderboard.keys())):
            break

    posidx = 1
    embed.description = f"{embed.description}### Lol :\n"

    for k, v in lolLeaderboard.items():
        if k > 9999999999999999999:
            if virtual_ids.get(str(k)):
                curUser = virtual_ids[str(k)]["name"]
            else:
                curUser = f"deleted_{k}"
        elif k > 9999999999999990000:
            for name, id in user_dict.items():
                if id == k:
                    curUser = name
                    break
        else:
            curUser = bot.get_user(k) or await bot.fetch_user(k)
        if k > 9999999999999999999:
            embed.description = f"{embed.description}{posidx}. {curUser} (compte virtuel) : {v} lol\n"
        elif k > 9999999999999990000:
            embed.description = f"{embed.description}{posidx}. {curUser} (ancien compte Genoze) : {v} lol\n"
        elif k == interaction.user.id and curUser:
            embed.description = f"{embed.description}{posidx}. **{curUser.mention} (vous) : {v} lol**\n"
            posUserLol = posidx
        elif posidx <= max_id and curUser:
            embed.description = f"{embed.description}{posidx}. {curUser.mention} : {v} lol\n"
        elif posidx <= max_id and not curUser:
            embed.description = f"{embed.description}{posidx}. {k} : {v} lol\n"
        elif posidx == max_id + 1:
            embed.description = f"{embed.description}\n"
        
        posidx += 1

        if posidx > max_id and (posUserLol != 0 or not check_member_of(interaction.user.id, lolLeaderboard.keys())):
            break
        
    posidx = 1
    embed.description = f"{embed.description}## Par messages :\n### Likes :\n"

    for k, v in likesLeaderboard_msg.items():
        if posidx <= max_id_msg:
            embed.description = f"{embed.description}{posidx}. {k} : {v} likes\n"
        elif posidx == max_id_msg + 1:
            embed.description = f"{embed.description}\n"

        posidx += 1

    posidx = 1
    embed.description = f"{embed.description}### Lol :\n"

    for k, v in lolLeaderboard_msg.items():
            if posidx <= max_id_msg:
                embed.description = f"{embed.description}{posidx}. {k} : {v} lol\n"
            elif posidx == max_id_msg + 1:
                embed.description = f"{embed.description}\n"
    
            posidx += 1

    embed.set_footer(text="Pour avoir le leaderboard de tous les messages jamais envoyés, allez à Solarys")

    await interaction.edit_original_response(content="", embed=embed)

@bot.tree.command(name="edit_message", description="Modifie un message Genoze.")
@app_commands.describe(message_id="Le message à modifier.")
async def edit_message(interaction: discord.Interaction, message_id: str):
    mid = int(message_id)
    message = await interaction.channel.fetch_message(mid)

    if isinstance(message, discord.Message) and message.author.id == bot_id:
        og_name = message.embeds[0].description.split("-# *")[1].split("*\n")[0]
        og_id = await get_id_from_username(og_name, message.embeds[0].title)

        if interaction.user.id != og_id and not check_member_of(interaction.user.id, admin_list):
            if og_id > 9999999999999999999:
                og_id = str(og_id)
                pala = 0
                for uid in virtual_ids[og_id]["users"]:
                    if interaction.user.id != uid:
                        pala += 1

                if pala == len(virtual_ids[og_id]["users"]):
                    await interaction.response.send_message(content="Vous ne pouvez pas éditer un message qui ne vous appartient pas.", ephemeral=True)
                    return
            else:
                await interaction.response.send_message(content="Vous ne pouvez pas éditer un message qui ne vous appartient pas.", ephemeral=True)
                return
        
        if len(message.embeds) == 1 and message.embeds[0].author.name == "Genoze":
            message_idx = -1
            for i in range(len(messages_list)):
                if check_member_of(mid, messages_list[i]["messages_published"]):
                    message_idx = i
                    break
            
            msg = None

            if message_idx < 0:
                await interaction.response.send_message(f"Une erreur est survenue lors de la modification du message.", ephemeral=True)
                return

            server = bot.get_guild(messages_list[message_idx]["servers_published"][0]) or await bot.fetch_guild(messages_list[message_idx]["servers_published"][0])
            channel = server.get_channel(channel_list[messages_list[message_idx]["servers_published"][0]]) or await server.fetch_channel(channel_list[messages_list[message_idx]["servers_published"][0]])
            msg = await channel.fetch_message(messages_list[message_idx]["messages_published"][0])
            contents = msg.embeds[0].description.split(filler)
            if len(contents) == 1:
                contents = msg.embeds[0].description.split('---\n')
            content = contents[len(contents) - 1]
            await interaction.response.send_modal(Edit(custom_id=str(mid), content=content))

@bot.tree.command(name="delete_message", description="Supprime un message Genoze.")
@app_commands.describe(message_id="Le message à supprimer.")
async def delete_message(interaction: discord.Interaction, message_id: str):
    mid = int(message_id)
    message = await interaction.channel.fetch_message(mid)

    if isinstance(message, discord.Message) and message.author.id == bot_id:
        og_name = message.embeds[0].description.split("-# *")[1].split("*\n")[0]
        og_id = await get_id_from_username(og_name, message.embeds[0].title)

        if interaction.user.id != og_id and not check_member_of(interaction.user.id, admin_list):
            if og_id > 9999999999999999999:
                og_id = str(og_id)
                pala = 0
                for uid in virtual_ids[og_id]["users"]:
                    if interaction.user.id != uid:
                        pala += 1

                if pala == len(virtual_ids[og_id]["users"]):
                    await interaction.response.send_message(content="Vous ne pouvez pas supprimer un message qui ne vous appartient pas.", ephemeral=True)
                    return
            else:
                await interaction.response.send_message(content="Vous ne pouvez pas supprimer un message qui ne vous appartient pas.", ephemeral=True)
                return
        
        await interaction.response.send_message("Supprime le message...", ephemeral=True)
        
        if len(message.embeds) == 1 and message.embeds[0].author.name == "Genoze":
            message_idx = -1
            for i in range(len(messages_list)):
                if check_member_of(mid, messages_list[i]["messages_published"]):
                    message_idx = i
                    break
            
            if message_idx != -1:
                for i, server_id in enumerate(messages_list[message_idx]["servers_published"]):
                    channel_id = channel_list.get(server_id)
                    server = bot.get_guild(server_id) or await bot.fetch_channel(server_id)
                    if server and channel_id:
                        channel = server.get_channel(channel_id) or await server.fetch_channel(channel_id)
                        try:
                            bot_message = channel.get_partial_message(messages_list[message_idx]["messages_published"][i])
                            await bot_message.delete()
                        except discord.HTTPException:
                            pass

                messages_list.pop(message_idx)

                async with aiofiles.open("messages.json", "w", encoding="utf-8") as f:
                    await f.write(json.dumps(messages_list, indent=4))

                await interaction.edit_original_response(content="Le message a été supprimé.")
            else:
                await interaction.response.send_message(content="Une erreur est survenue lors de la suppression.")

@bot.tree.command(name="report", description="Signale un message Genoze.")
@app_commands.describe(message_id="Le message à signaler.")
async def reportfn(interaction: discord.Interaction, message_id: str):
    mid = int(message_id)

    message = await interaction.channel.fetch_message(mid)
    if isinstance(message, discord.Message) and message.author.id == bot_id:
        if len(message.embeds) == 1 and message.embeds[0].author.name == "Genoze":
            await interaction.response.send_modal(Report(custom_id=str(mid)))

@bot.tree.command(name="register_channel", description="[ADMIN GENOZE] Enregistre un salon Genoze.")
@app_commands.describe(channel="Le salon à enregistrer.")
async def register_channel(interaction: discord.Interaction, channel: discord.TextChannel = None):
    if not check_member_of(interaction.user.id, admin_list):
        await interaction.response.send_message("Seul un administrateur Genoze peut exécuter cette commande.", ephemeral=True)
        return

    await interaction.response.send_message("Enregistre le salon...")

    if channel == None:
        channel = interaction.channel

    if interaction.guild_id in channel_list.keys():
        registered_channel = interaction.guild.get_channel(channel_list[interaction.guild_id]) or await interaction.guild.fetch_channel(channel_list[interaction.guild_id])
        await interaction.edit_original_response(content=f"Le serveur a déjà un salon enregistré : {registered_channel.jump_url}, un serveur ne peut pas avoir plus d'un salon enregistré. Si vous voulez changer de salon, faites `/unregister_channel`.")
        return

    channel_list[interaction.guild_id] = channel.id

    async with aiofiles.open("channels.txt", "a", encoding="utf-8") as f:
        await f.write(f"{interaction.guild_id}/{channel.id}\n")

    await interaction.edit_original_response(content=f"Le salon {channel.jump_url} a bien été enregistré comme salon Genoze pour le serveur {interaction.guild.name}.")

@bot.tree.command(name="unregister_channel", description="[ADMIN GENOZE] Supprime un salon Genoze.")
@app_commands.describe(server_id="Le serveur à supprimer.")
async def unregister_channel(interaction: discord.Interaction, server_id: str = None):
    if not check_member_of(interaction.user.id, admin_list):
        await interaction.response.send_message("Seul un administrateur Genoze peut exécuter cette commande.", ephemeral=True)
        return

    await interaction.response.send_message("Supprime le salon de la liste...")

    custom_id = False

    if server_id == None:
        server_idd = interaction.guild_id
    else:
        server_idd = int(server_id)
        custom_id = True

    if server_idd in channel_list.keys():
        if custom_id == False:
            registered_channel = interaction.guild.get_channel(channel_list[server_idd]) or await interaction.guild.fetch_channel(channel_list[server_idd])
        del channel_list[server_idd]
        async with aiofiles.open("channels.txt", "w", encoding="utf-8") as f:
            for k, v in channel_list.items():
                await f.write(f"{k}/{v}\n")
        if custom_id == False:
            await interaction.edit_original_response(content=f"Le salon enregistré ({registered_channel.jump_url}) a bien été supprimé de la liste de Genoze.")
        else:
            await interaction.edit_original_response(content=f"Le salon enregistré du serveur {server_id} a bien été supprimé de la liste de Genoze.")
    else:
        await interaction.edit_original_response(content=f"Aucun salon Genoze n'a été enregistré pour ce serveur.")

@bot.tree.command(name="ban", description="[ADMIN GENOZE] Bannit un utilisateur.")
@app_commands.describe(user="L'utilisateur à bannir.", user_id="L'identifiant de l'utilisateur à bannir (pour les comptes virtuels).")
async def ban(interaction: discord.Interaction, user: discord.User = None, user_id: str = None):
    if not check_member_of(interaction.user.id, admin_list):
        await interaction.response.send_message("Seul un administrateur Genoze peut exécuter cette commande.", ephemeral=True)
        return

    if user == None and user_id == None:
        await interaction.response.send_message("Vous devez préciser l'utilisateur à bannir.", ephemeral=True)
        return
    
    if user_id != None:
        user_id = int(user_id)
    else:
        user_id = user.id
    
    if user == None and user_id <= 9999999999999999999:
        user = bot.get_user(user_id) or await bot.fetch_user(user_id)

    if interaction.user == user:
        await interaction.response.send_message("Vous ne pouvez pas vous bannir.", ephemeral=True)
        return
    
    if user_id == 0:
        user_id = user.id

    user_name = user_id
    if user_id <= 9999999999999999999:
        user_name = user.global_name
    else:
        user_name = virtual_ids[str(user_id)]["name"]

    await interaction.response.send_message(f"Bannit l'utilisateur {user_name} de Genoze...")

    if check_member_of(user_id, ban_list):
        await interaction.edit_original_response(content=f"{user_name} est déjà banni.e.")
        return
    
    ban_list.add(user_id)

    async with aiofiles.open("ban_list.txt", "a", encoding="utf-8") as f:
        await f.write(f"{user_id}\n")

    await interaction.edit_original_response(content=f"{user_name} est désormais banni.e.")

@bot.tree.command(name="unban", description="[ADMIN GENOZE] Débannit un utilisateur.")
@app_commands.describe(user="L'utilisateur à débannir.", user_id="L'identifiant de l'utilisateur à débannir (pour les comptes virtuels).")
async def unban(interaction: discord.Interaction, user: discord.User = None, user_id: str = None):
    if not check_member_of(interaction.user.id, admin_list):
        await interaction.response.send_message("Seul un administrateur Genoze peut exécuter cette commande.", ephemeral=True)
        return
    
    if user == None and user_id == None:
        await interaction.response.send_message("Vous devez préciser l'utilisateur à débannir.", ephemeral=True)
        return
    
    if user_id != None:
        user_id = int(user_id)
    else:
        user_id = user.id
    
    if user == None and user_id <= 9999999999999999999:
        user = bot.get_user(user_id) or await bot.fetch_user(user_id)

    if user_id == 0:
        user_id = user.id

    user_name = user_id
    if user_id <= 9999999999999999999:
        user_name = user.global_name
    else:
        user_name = virtual_ids[str(user_id)]["name"]

    await interaction.response.send_message(f"Débannit l'utilisateur {user_name} de Genoze...")

    if not check_member_of(user_id, ban_list):
        await interaction.edit_original_response(content=f"{user_name} n'est pas banni.e.")
        return
    
    ban_list.remove(user_id)

    async with aiofiles.open("ban_list.txt", "w", encoding="utf-8") as f:
        for v in ban_list:
            await f.write(f"{v}\n")

    await interaction.edit_original_response(content=f"{user_name} est désormais débanni.e.")

@bot.tree.command(name="op", description="[ADMIN GENOZE] Rend un utilisateur administrateur.")
@app_commands.describe(user="L'utilisateur à rendre administrateur.")
async def op(interaction: discord.Interaction, user: discord.User):
    if not check_member_of(interaction.user.id, admin_list):
        await interaction.response.send_message("Seul un administrateur Genoze peut exécuter cette commande.", ephemeral=True)
        return
    
    await interaction.response.send_message(f"Rend l'utilisateur {user.global_name} administrateur de Genoze...")

    if check_member_of(user.id, admin_list):
        await interaction.edit_original_response(content=f"{user.global_name} est déjà administrateur.rice.")
        return
    
    admin_list.add(user.id)

    async with aiofiles.open("admin_list.txt", "a", encoding="utf-8") as f:
        await f.write(f"{user.id}\n")

    await interaction.edit_original_response(content=f"{user.global_name} est désormais administrateur.rice.")

@bot.tree.command(name="deop", description="[ADMIN GENOZE] Enlève le rang d'administrateur à un utilisateur.")
@app_commands.describe(user="L'utilisateur à dérank.")
async def deop(interaction: discord.Interaction, user: discord.User):
    if not check_member_of(interaction.user.id, admin_list):
        await interaction.response.send_message("Seul un administrateur Genoze peut exécuter cette commande.", ephemeral=True)
        return
    
    if interaction.user == user:
        await interaction.response.send_message("Vous ne pouvez pas vous dérank.", ephemeral=True)
        return

    await interaction.response.send_message(f"Dérank l'utilisateur {user.global_name} de Genoze...")

    if not check_member_of(user.id, admin_list):
        await interaction.edit_original_response(content=f"{user.global_name} n'est pas administrateur.rice.")
        return
    
    admin_list.remove(user.id)
    async with aiofiles.open("admin_list.txt", "w", encoding="utf-8") as f:
        for v in admin_list:
            await f.write(f"{v}\n")

    await interaction.edit_original_response(content=f"{user.global_name} n'est désormais plus administrateur.rice.")

@bot.tree.command(name="register_virtual_account", description="[ADMIN SEV] Enregistre un compte virtuel Genoze.")
@app_commands.describe(name="Le nom du compte virtuel.", pp_url="Le lien vers la photo de profil.", channel="Le salon où enregistrer.")
async def register_virtual_account(interaction: discord.Interaction, name: str, pp_url: str, channel: discord.TextChannel = None):
    global virtual_ids_idx

    if not check_member_of(interaction.user.id, validated_users):
        await interaction.response.send_message(content=f"Avant de pouvoir créer un compte virtuel, il est important que vous **acceptiez notre politique de confidentialité *(`/privacy`)* et nos conditions générales d'utilisation *(`/rules`)***. On ne vous le redemandera plus après.\n-# {interaction.user.mention} ||{interaction.user.id}||", ephemeral=True, view=RulesBtn())
        return

    if not interaction.user.guild_permissions.ban_members:
        await interaction.response.send_message("Seul une personne ayant les permissions d'administrateur peut utiliser cette commande.", ephemeral=True)
        return
    
    if not validators.url(pp_url):
        await interaction.response.send_message(f"L'adresse précisée est invalide : {pp_url}", ephemeral=True)
        return

    await interaction.response.send_message("Enregistre le compte virtuel...")

    if channel == None:
        channel = interaction.channel

    if str(interaction.guild_id) in custom_account_channel_list.keys():
        if str(channel.id) in custom_account_channel_list[str(interaction.guild_id)].keys():
            await interaction.edit_original_response(content=f"Le salon a déjà un compte virtuel enregistré : {virtual_ids[str(custom_account_channel_list[str(interaction.guild_id)][str(channel.id)])]['name']}, un salon ne peut pas avoir plus d'un compte virtuel enregistré.")
            return

    virtual_ids_idx += 1

    if custom_account_channel_list.get(str(interaction.guild_id)) == None:
        custom_account_channel_list[str(interaction.guild_id)] = {}

    custom_account_channel_list[str(interaction.guild_id)][str(channel.id)] = virtual_ids_idx
    
    virtual_ids[str(virtual_ids_idx)] = {
        "name": name,
        "pp_url": pp_url,
        "users": [interaction.user.id]
    }

    async with aiofiles.open("custom_account_channels.json", "w", encoding="utf-8") as f:
        await f.write(json.dumps(custom_account_channel_list, indent=4))

    async with aiofiles.open("virtual_ids.json", "w", encoding="utf-8") as f:
        await f.write(json.dumps(virtual_ids, indent=4))

    await interaction.edit_original_response(content=f"Le compte virtuel {name} a bien été enregistré à l'identifiant {virtual_ids_idx}.")

@bot.tree.command(name="unregister_virtual_account", description="[ADMIN SERV] Supprime un compte virtuel Genoze.")
@app_commands.describe(virtual_id="L'identifiant du compte virtuel.")
async def unregister_virtual_account(interaction: discord.Interaction, virtual_id: str):
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("Seul une personne ayant les permissions d'administrateur peut utiliser cette commande.", ephemeral=True)
        return

    await interaction.response.send_message("Supprime le compte virtuel...")

    if str(interaction.guild_id) in custom_account_channel_list.keys():
        if int(virtual_id) in custom_account_channel_list[str(interaction.guild_id)].values():
            for cid, vid in custom_account_channel_list[str(interaction.guild_id)].items():
                if vid == int(virtual_id):
                    break

            old_name = virtual_ids[virtual_id]["name"]
            del virtual_ids[virtual_id]
            del custom_account_channel_list[str(interaction.guild_id)][cid]
            async with aiofiles.open("custom_account_channels.json", "w", encoding="utf-8") as f:
                await f.write(json.dumps(custom_account_channel_list, indent=4))
            async with aiofiles.open("virtual_ids.json", "w", encoding="utf-8") as f:
                await f.write(json.dumps(virtual_ids, indent=4))
            await interaction.edit_original_response(content=f"Le compte virtuel {old_name} a bien été supprimé de Genoze.")
            return

    await interaction.edit_original_response(content=f"Aucun compte virtuel Genoze n'est enregistré avec cet identifiant.")

@bot.tree.command(name="guild_ban", description="[ADMIN SERV] Bannit localement un utilisateur.")
@app_commands.describe(user="L'utilisateur à bannir.", user_id="L'identifiant de l'utilisateur à bannir (pour les comptes virtuels).")
async def guild_ban(interaction: discord.Interaction, user: discord.User = None, user_id: str = None):
    if not interaction.user.guild_permissions.ban_members:
        await interaction.response.send_message("Seul une personne ayant les permissions de bannir quelqu'un peut utiliser cette commande.", ephemeral=True)
        return

    if user == None and user_id == None:
        await interaction.response.send_message("Vous devez préciser l'utilisateur à bannir.", ephemeral=True)
        return

    if user_id != None:
        user_id = int(user_id)
    else:
        user_id = user.id
    
    if user == None and user_id <= 9999999999999999999:
        user = bot.get_user(user_id) or await bot.fetch_user(user_id)

    if user_id == 0:
        user_id = user.id

    if interaction.user == user:
        await interaction.response.send_message("Vous ne pouvez pas vous bannir.", ephemeral=True)
        return
    
    user_name = user_id
    if user_id <= 9999999999999999999:
        user_name = user.global_name
    else:
        user_name = virtual_ids[str(user_id)]["name"]
    
    await interaction.response.send_message(f"Bannit l'utilisateur {user_name} du serveur...")

    if check_member_of(str(user_id), server_bans.keys()):
        if check_member_of(interaction.guild.id, server_bans[str(user_id)]):
            await interaction.edit_original_response(content=f"{user_name} est déjà banni.e ici.")
            return
        server_bans[str(user_id)].append(interaction.guild.id)
    else:
        server_bans[str(user_id)] = [interaction.guild.id]

    async with aiofiles.open("server_bans.json", "w", encoding="utf-8") as f:
        await f.write(json.dumps(server_bans, indent=4))

    await interaction.edit_original_response(content=f"{user_name} est désormais banni.e ici.")

@bot.tree.command(name="guild_unban", description="[ADMIN SERV] Débannit un utilisateur banni localement.")
@app_commands.describe(user="L'utilisateur à débannir.", user_id="L'identifiant de l'utilisateur à débannir (pour les comptes virtuels).")
async def guild_unban(interaction: discord.Interaction, user: discord.User = None, user_id: str = None):
    if not interaction.user.guild_permissions.ban_members:
        await interaction.response.send_message("Seul une personne ayant les permissions de bannir quelqu'un peut utiliser cette commande.", ephemeral=True)
        return
    
    if user == None and user_id == None:
        await interaction.response.send_message("Vous devez préciser l'utilisateur à débannir.", ephemeral=True)
        return
    
    if user_id != None:
        user_id = int(user_id)
    else:
        user_id = user.id
    
    if user == None and user_id <= 9999999999999999999:
        user = bot.get_user(user_id) or await bot.fetch_user(user_id)

    if user_id == 0:
        user_id = user.id

    user_name = user_id
    if user_id <= 9999999999999999999:
        user_name = user.global_name
    else:
        user_name = virtual_ids[str(user_id)]["name"]

    await interaction.response.send_message(f"Débannit l'utilisateur {user_name} du serveur...")

    if not check_member_of(str(user_id), server_bans.keys()):
        await interaction.edit_original_response(content=f"{user_name} n'est pas banni.e.")
        return
    
    if not check_member_of(interaction.guild.id, server_bans[str(user_id)]):
        await interaction.edit_original_response(content=f"{user_name} n'est pas banni.e.")
        return

    for i in range(len(server_bans[str(user_id)])):
        if server_bans[str(user_id)][i] == interaction.guild.id:
            server_bans[str(user_id)].pop(i)
            break

    if len(server_bans[str(user_id)]) == 0:
        server_bans.pop(str(user_id))

    async with aiofiles.open("server_bans.json", "w", encoding="utf-8") as f:
        await f.write(json.dumps(server_bans, indent=4))

    await interaction.edit_original_response(content=f"{user_name} est désormais débanni.e du serveur.")

@bot.tree.command(name="add_va_member", description="[MEMBRE COMPTE VIRTUEL/ADMIN SERV] Ajoute un membre au compte virtuel.")
@app_commands.describe(user="L'utilisateur à ajouter.", virtual_id="L'identifiant du compte virtuel.")
async def add_va_member(interaction: discord.Interaction, user: discord.User, virtual_id: str):
    if not check_member_of(virtual_id, virtual_ids.keys()):
        await interaction.response.send_message("Cet identifiant n'est pas associé à un compte virtuel.", ephemeral=True)
        return

    if not check_member_of(interaction.user.id, virtual_ids[virtual_id]["users"]) and not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("Seul un membre du compte virtuel ou un administrateur peut ajouter d'autres membres au compte.", ephemeral=True)
        return

    if not check_member_of(user.id, validated_users):
        try:
            await user.send(content=f"{interaction.user.display_name} de {virtual_ids[virtual_id]['name']} (dans le serveur {interaction.guild.name}) souhaiterait vous ajouter à son compte virtuel, mais il est important que vous **acceptiez notre politique de confidentialité *(`/privacy`)* et nos conditions générales d'utilisation *(`/rules`)*** avant d'être ajouté.e. On ne vous le redemandera plus après.\n-# ||{user.id}|| ++{virtual_id}", view=RulesBtn())
        except:
            await interaction.channel.send(content=f"{interaction.user.display_name} de {virtual_ids[virtual_id]['name']} (dans le serveur {interaction.guild.name}) souhaiterait vous ajouter à son compte virtuel, mais il est important que vous **acceptiez notre politique de confidentialité *(`/privacy`)* et nos conditions générales d'utilisation *(`/rules`)*** avant d'être ajouté.e. On ne vous le redemandera plus après.\n-# {user.mention} ||{user.id}|| ++{virtual_id}", view=RulesBtn())
        await interaction.response.send_message(f"{user.display_name} n'a pas encore accepté la politique de confidentialité. Il sera automatiquement ajouté après l'avoir accepté.", ephemeral=True)
        return
    
    await interaction.response.send_message(f"Ajoute {user.global_name} au compte virtuel {virtual_ids[virtual_id]['name']}...")

    if check_member_of(user.id, virtual_ids[virtual_id]["users"]):
        await interaction.edit_original_response(content=f"{user.global_name} est déjà membre du compte virtuel.")
        return
    
    virtual_ids[virtual_id]["users"].append(user.id)

    async with aiofiles.open("virtual_ids.json", "w", encoding="utf-8") as f:
        await f.write(json.dumps(virtual_ids, indent=4))

    await interaction.edit_original_response(content=f"{user.global_name} est désormais membre du compte virtuel.")

@bot.tree.command(name="remove_va_member", description="[MEMBRE COMPTE VIRTUEL/ADMIN SERV] Retire un membre au compte virtuel.")
@app_commands.describe(user="L'utilisateur à retirer.", virtual_id="L'identifiant du compte virtuel.")
async def remove_va_member(interaction: discord.Interaction, user: discord.User, virtual_id: str):
    if not check_member_of(interaction.user.id, virtual_ids[virtual_id]["users"]) and not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("Seul un membre du compte virtuel ou un administrateur peut retirer d'autres membres au compte.", ephemeral=True)
        return
    
    await interaction.response.send_message(f"Retire {user.global_name} au compte virtuel {virtual_ids[virtual_id]['name']}...")

    if not check_member_of(user.id, virtual_ids[virtual_id]["users"]):
        await interaction.edit_original_response(content=f"{user.global_name} n'est pas membre du compte virtuel.")
        return
    
    virtual_ids[virtual_id]["users"].remove(user.id)

    async with aiofiles.open("virtual_ids.json", "w", encoding="utf-8") as f:
        await f.write(json.dumps(virtual_ids, indent=4))

    await interaction.edit_original_response(content=f"{user.global_name} n'est plus membre du compte virtuel.\n-# Si vous vous êtes retiré par accident, demandez à un autre membre ou à l'administration de votre serveur de vous rajouter.")

async def messagefn(message: discord.Message, author: dict):
    if not check_member_of(author["id"], ban_list):
        if author["id"] <= 9999999999999999999 and not check_member_of(author["name"], user_dict.keys()):
            user_dict[author["name"]] = author["id"]
            async with aiofiles.open("user_dict.txt", "a", encoding="utf-8") as f:
                await f.write(f"{author['name']}/{author['id']}\n")
        message_data = {
            "author_id": author["id"],
            "servers_published": [],
            "messages_published": [],
            "likes": 0,
            "lol": 0
        }
        embed = discord.Embed(
            title=author["display_name"],
            description=f"-# *{author['name']}*\n{filler}\n{message.content}",
            color=discord.Color.from_rgb(7, 106, 68),
            timestamp=datetime.datetime.now(tz.gettz("Europe/Paris"))
        )
        if author["id"] > 9999999999999999999:
            embed.color=discord.Color.from_rgb(249, 163, 6)
            embed.title=f"{author['display_name']} *(compte virtuel)*"
            embed.description=f"-# *{author['name']}*\n-# *({author['id']})*\n{filler}\n{message.content}"
        embed.set_author(
            name="Genoze"
        )
        embed.set_footer(
            text=message.guild.name,
            icon_url=message.guild.icon.url
        )
        embed.set_thumbnail(url=author["avatar_url"])
        if len(message.attachments) >= 1:
            firstImage = False
            for i in message.attachments:
                if not firstImage and i.content_type.split("/")[0] == "image":
                    embed.set_image(url=i.url)
                    firstImage = True
                    continue
                embed.add_field(name=i.filename, value=i.url, inline=False)
        elif author["id"] <= 9999999999999999999:
            await message.delete()
        if message.content.startswith("https://klipy.com/gifs/"):
            slugs = message.content.strip("/").split("/")[-1]
            klipy_api_url = f"https://api.klipy.com/api/v1/{klipy_api_key}/gifs/items?slugs={slugs}"

            async with aiohttp.ClientSession() as session:
                async with session.get(klipy_api_url) as response:
                    if response.status == 200:
                        headers = response.headers
                        remaining = headers.get("x-ratelimit-remaining")
                        remainingText = ""
                        data = await response.json()
                        try:
                            gif_url = data["data"]["data"][0]["file"]["hd"]["gif"]["url"]
                            embed.set_image(url=gif_url)
                            if remaining:
                                remainingText = f"-# Malheureusement, Genoze est limité par Klipy, il reste {remaining}/100 requêtes disponibles pour cette heure."
                            embed.description = f"{embed.description.split(filler)[0]}{filler}\n{remainingText}"
                        except:
                            pass
        elif message.content.endswith(".gif"):
            embed.set_image(url=message.content)
            embed.description = f"{embed.description.split(filler)[0]}{filler}\n"
        embed.add_field(name="Likes", value="0", inline=True)
        embed.add_field(name="Lol", value="0", inline=True)
        needCheck = False
        if message.reference and isinstance(message.reference.resolved, discord.Message):
            reply = message.reference.resolved
            if reply.author.id == bot_id:
                reply_msgs = reply.embeds[0].description.split(filler)
                if len(reply_msgs) == 1:
                    reply_msgs = reply.embeds[0].description.split('\n---\n')
                reply_msg = reply_msgs[len(reply_msgs) - 1]
                embed.description = f"{embed.description.split(filler)[0]}{filler}\n{reply.embeds[0].title} (le {datetime.datetime.now(tz.gettz('Europe/Paris')).strftime('%d/%m/%Y à %H:%M')}:{reply.embeds[0].timestamp.minute}) : \"{reply_msg}\"\n{filler}\n{message.content}"
        if check_member_of(str(author["sender_id"]), server_bans.keys()):
            needCheck = True
        for server_id, channel_id in channel_list.items():
            try:
                server = bot.get_guild(server_id) or await bot.fetch_guild(server_id)
                channel = server.get_channel(channel_id) or await server.fetch_channel(channel_id)
                if needCheck:
                    if check_member_of(server_id, server_bans[str(author["sender_id"])]):
                        try:
                            real_sender = message.guild.get_member(author["sender_id"]) or await message.guild.fetch_member(author["sender_id"])
                            await real_sender.send(content=f"Votre [message]({message.channel.jump_url}) n'a pas été transféré sur {server.name} car vous y êtes banni.e.")
                        except:
                            pass
                        continue
                try:
                    bot_message = await channel.send(embed=embed, view=MessageBtns(timeout=None))
                    message_data["servers_published"].append(server_id)
                    message_data["messages_published"].append(bot_message.id)
                except:
                    for member in server.members:
                        if member.guild_permissions.administrator:
                            try:
                                await member.send(content=f"Le [salon Genoze]({channel.jump_url}) est inaccessible pour le bot. Vérifiez que le salon permet au bot d'écrire, de gérer les messages, de voir les messages et de voir le salon. Si vous souhaitez enlever Genoze, demandez à un admin Genoze de le retirer\n-# Ce message a été envoyé à tous ceux possédant les permissions d'administrateur sur le serveur {server.name}.")
                            except:
                                pass
            except discord.NotFound:
                for member_id in admin_list:
                    member = bot.get_user(member_id) or await bot.fetch_user(member_id)
                    try:
                        await member.send(content=f"Le serveur avec comme id {server_id} est inaccessible par le bot, cela veut dire qu'un administrateur a retiré le bot sans prévenir l'administration Genoze. Faites `/unregister_channel server_id:{server_id}` ou prévenez les administrateurs du serveur pour arrêter de recevoir ce genre de messages.")
                    except:
                        pass
        
        messages_list.append(message_data)

        async with aiofiles.open("messages.json", "w", encoding="utf-8") as f:
            await f.write(json.dumps(messages_list, indent=4))
            
        for server_id_idx in range(len(message_data["servers_published"])):
            server_id = message_data["servers_published"][server_id_idx]
            channel_id = channel_list[server_id]
            server = bot.get_guild(server_id) or await bot.fetch_guild(server_id)
            channel = server.get_channel(channel_id) or await server.fetch_channel(channel_id)
            bot_message = channel.get_partial_message(message_data["messages_published"][server_id_idx]) or await channel.fetch_message(message_data["messages_published"][server_id_idx])
            await bot_message.add_reaction(thumbsup)
            await bot_message.add_reaction(lol)
    else:
        try:
            real_sender = message.guild.get_member(author["sender_id"]) or await message.guild.fetch_member(author["sender_id"])
            await real_sender.send(content=f"Votre [message]({message.channel.jump_url}) n'a pas été transféré sur les autres serveurs car vous êtes banni.e.")
        except:
            pass
        if author["id"] <= 9999999999999999999:
            await message.delete()

@bot.event
async def on_message(message: discord.Message):
    if message.guild and not message.author.bot:
        if message.channel.id == channel_list.get(message.guild.id):
            author = {
                "id": message.author.id,
                "display_name": message.author.display_name,
                "name": message.author.name,
                "avatar_url": message.author.display_avatar.url,
                "sender_id": message.author.id
            }
            if not check_member_of(message.author.id, validated_users):
                pending_messages[message.author.id] = message
                pending_authors[message.author.id] = author
                try:
                    await message.author.send(content=f"Avant d'envoyer un message sur Genoze, il est important que vous **acceptiez notre politique de confidentialité *(`/privacy`)* et nos conditions générales d'utilisation *(`/rules`)***. On ne vous le redemandera plus après.\n-# ||{message.author.id}||", view=RulesBtn())
                except:
                    await message.channel.send(content=f"Avant d'envoyer un message sur Genoze, il est important que vous **acceptiez notre politique de confidentialité *(`/privacy`)* et nos conditions générales d'utilisation *(`/rules`)***. On ne vous le redemandera plus après.\n-# {message.author.mention} ||{message.author.id}||", view=RulesBtn())
                return
            await messagefn(message, author)
        elif custom_account_channel_list.get(str(message.guild.id)) and str(message.channel.id) in custom_account_channel_list.get(str(message.guild.id)).keys():
            vid = str(custom_account_channel_list[str(message.guild.id)][str(message.channel.id)])

            pala = 0
            for uid in virtual_ids[vid]["users"]:
                if message.author.id != uid:
                    pala += 1

            if pala == len(virtual_ids[vid]["users"]):
                await message.author.send(content="Vous ne pouvez pas envoyer un message dans un compte virtuel dont vous n'êtes pas membre.")
            else:
                author = {
                    "id": int(vid),
                    "display_name": virtual_ids[vid]["name"],
                    "name": str.lower(virtual_ids[vid]["name"]),
                    "avatar_url": virtual_ids[vid]["pp_url"],
                    "sender_id": message.author.id
                }
                if not check_member_of(message.author.id, validated_users):
                    pending_messages[message.author.id] = message
                    pending_authors[message.author.id] = author
                    try:
                        await message.author.send(content=f"Avant d'envoyer un message sur Genoze, il est important que vous **acceptiez notre politique de confidentialité *(`/privacy`)* et nos conditions générales d'utilisation *(`/rules`)***. On ne vous le redemandera plus après.\n-# ||{message.author.id}||", view=RulesBtn())
                    except:
                        await message.channel.send(content=f"Avant d'envoyer un message sur Genoze, il est important que vous **acceptiez notre politique de confidentialité *(`/privacy`)* et nos conditions générales d'utilisation *(`/rules`)***. On ne vous le redemandera plus après.\n-# {message.author.mention} ||{message.author.id}||", view=RulesBtn())
                    return
                await messagefn(message, author)
    await bot.process_commands(message)

async def update_message_reactions(payLoad: discord.RawReactionActionEvent, value: int):
    if payLoad.user_id != bot_id:
        if str(payLoad.emoji) == thumbsup or str(payLoad.emoji) == lol:
            message_idx = -1
            for i in range(len(messages_list)):
                if check_member_of(payLoad.message_id, messages_list[i]["messages_published"]):
                    message_idx = i
                    break

            if message_idx == -1:
                return

            server = bot.get_guild(payLoad.guild_id) or await bot.fetch_guild(payLoad.guild_id)
            channel = server.get_channel(payLoad.channel_id) or await server.fetch_channel(payLoad.channel_id)
            msg = await channel.fetch_message(payLoad.message_id)
            embed = discord.Embed(
                title=msg.embeds[0].title,
                description=msg.embeds[0].description,
                color=msg.embeds[0].color,
                timestamp=msg.embeds[0].timestamp
            )
            embed.set_author(name=msg.embeds[0].author.name)
            embed.set_footer(text=msg.embeds[0].footer.text, icon_url=msg.embeds[0].footer.icon_url)
            embed.set_thumbnail(url=msg.embeds[0].thumbnail.url)
            if msg.embeds[0].image.url != None:
                embed.set_image(url=msg.embeds[0].image.url)
            if len(msg.embeds[0].fields) - 2 > 0:
                for i in range(len(msg.embeds[0].fields) - 2):
                    embed.add_field(name=msg.embeds[0].fields[i].name, value=msg.embeds[0].fields[i].value, inline=False)
            prev_like = messages_list[message_idx]["likes"]
            prev_lol = messages_list[message_idx]["lol"]
            if str(payLoad.emoji) == thumbsup:
                embed.add_field(name="Likes", value=f"{prev_like + value}", inline=True)
                messages_list[message_idx]["likes"] += value
            else:
                embed.add_field(name="Likes", value=f"{prev_like}", inline=True)
            if str(payLoad.emoji) == lol:
                embed.add_field(name="Lol", value=f"{prev_lol + value}", inline=True)
                messages_list[message_idx]["lol"] += value
            else:
                embed.add_field(name="Lol", value=f"{prev_lol}", inline=True)
            
            for i, server_id in enumerate(messages_list[message_idx]["servers_published"]):
                channel_id = channel_list.get(server_id)
                server = bot.get_guild(server_id) or await bot.fetch_channel(server_id)
                if server and channel_id:
                    channel = server.get_channel(channel_id) or await server.fetch_channel(channel_id)
                    try:
                        target_msg = channel.get_partial_message(messages_list[message_idx]["messages_published"][i])
                        await target_msg.edit(embed=embed)
                    except discord.HTTPException:
                        pass

            async with aiofiles.open("messages.json", "w", encoding="utf-8") as f:
                await f.write(json.dumps(messages_list, indent=4))

@bot.event
async def on_raw_reaction_add(payLoad: discord.RawReactionActionEvent):
    await update_message_reactions(payLoad, 1)

@bot.event
async def on_raw_reaction_remove(payLoad: discord.RawReactionActionEvent):
    await update_message_reactions(payLoad, -1)

token = os.getenv("TWEET_TOKEN")
bot.run(token)