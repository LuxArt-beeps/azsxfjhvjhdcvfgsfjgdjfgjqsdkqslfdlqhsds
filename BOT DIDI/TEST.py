import discord
from discord.ext import commands
import asyncio
import random
import json
import os
from datetime import datetime, timedelta
from typing import Optional
import aiohttp

# Configuration
intents = discord.Intents.all()
bot = commands.Bot(command_prefix="!", intents=intents, help_command=None)

# Stockage des données (à remplacer par une vraie base de données en production)
data = {
    "warnings": {},
    "muted_words": [],
    "reminders": [],
    "music_queue": {},
    "guild_config": {},
    "user_levels": {},
    "marriages": {},
    "user_profiles": {},
    "reputation": {}
}

# Sauvegarder/Charger les données
def save_data():
    with open("bot_data.json", "w") as f:
        json.dump(data, f, indent=4)

def load_data():
    global data
    if os.path.exists("bot_data.json"):
        with open("bot_data.json", "r") as f:
            data = json.load(f)

# ==================== MODÉRATION ====================

@bot.command(name="ban")
@commands.has_permissions(ban_members=True)
async def ban(ctx, member: discord.Member, *, reason="Aucune raison fournie"):
    """Ban un membre du serveur"""
    await member.ban(reason=reason)
    await ctx.send(f"✅ {member.mention} a été banni. Raison: {reason}")

@bot.command(name="kick")
@commands.has_permissions(kick_members=True)
async def kick(ctx, member: discord.Member, *, reason="Aucune raison fournie"):
    """Kick un membre du serveur"""
    await member.kick(reason=reason)
    await ctx.send(f"✅ {member.mention} a été kick. Raison: {reason}")

@bot.command(name="mute")
@commands.has_permissions(moderate_members=True)
async def mute(ctx, member: discord.Member, duration: int = 60, *, reason="Aucune raison fournie"):
    """Mute un membre (durée en minutes)"""
    await member.timeout(timedelta(minutes=duration), reason=reason)
    await ctx.send(f"🔇 {member.mention} a été mute pour {duration} minutes. Raison: {reason}")

@bot.command(name="unmute")
@commands.has_permissions(moderate_members=True)
async def unmute(ctx, member: discord.Member):
    """Unmute un membre"""
    await member.timeout(None)
    await ctx.send(f"🔊 {member.mention} n'est plus mute.")

@bot.command(name="clear")
@commands.has_permissions(manage_messages=True)
async def clear(ctx, amount: int = 10):
    """Supprime un nombre de messages"""
    await ctx.channel.purge(limit=amount + 1)
    msg = await ctx.send(f"🧹 {amount} messages supprimés.")
    await asyncio.sleep(3)
    await msg.delete()

@bot.command(name="warn")
@commands.has_permissions(moderate_members=True)
async def warn(ctx, member: discord.Member, *, reason="Aucune raison fournie"):
    """Avertir un membre"""
    user_id = str(member.id)
    if user_id not in data["warnings"]:
        data["warnings"][user_id] = []
    data["warnings"][user_id].append({
        "reason": reason,
        "moderator": str(ctx.author.id),
        "date": datetime.now().isoformat()
    })
    save_data()
    await ctx.send(f"⚠️ {member.mention} a reçu un avertissement. Raison: {reason}\nTotal: {len(data['warnings'][user_id])} avertissements")

@bot.command(name="warnings")
async def warnings(ctx, member: discord.Member = None):
    """Voir les avertissements d'un membre"""
    if member is None:
        member = ctx.author
    user_id = str(member.id)
    warns = data["warnings"].get(user_id, [])
    if not warns:
        await ctx.send(f"{member.mention} n'a aucun avertissement.")
    else:
        embed = discord.Embed(title=f"Avertissements de {member.name}", color=discord.Color.orange())
        for i, warn in enumerate(warns, 1):
            embed.add_field(name=f"Avertissement {i}", value=f"Raison: {warn['reason']}\nDate: {warn['date'][:10]}", inline=False)
        await ctx.send(embed=embed)

@bot.command(name="slowmode")
@commands.has_permissions(manage_channels=True)
async def slowmode(ctx, seconds: int):
    """Active le slowmode sur un salon"""
    await ctx.channel.edit(slowmode_delay=seconds)
    await ctx.send(f"⏱️ Slowmode activé: {seconds} secondes entre chaque message.")

@bot.command(name="lock")
@commands.has_permissions(manage_channels=True)
async def lock(ctx):
    """Verrouille un salon"""
    await ctx.channel.set_permissions(ctx.guild.default_role, send_messages=False)
    await ctx.send("🔒 Salon verrouillé.")

@bot.command(name="unlock")
@commands.has_permissions(manage_channels=True)
async def unlock(ctx):
    """Déverrouille un salon"""
    await ctx.channel.set_permissions(ctx.guild.default_role, send_messages=True)
    await ctx.send("🔓 Salon déverrouillé.")

@bot.command(name="unban")
@commands.has_permissions(ban_members=True)
async def unban(ctx, user_id: int):
    """Unban un utilisateur via son ID"""
    user = await bot.fetch_user(user_id)
    await ctx.guild.unban(user)
    await ctx.send(f"✅ {user.name} a été débanni.")

@bot.command(name="softban")
@commands.has_permissions(ban_members=True)
async def softban(ctx, member: discord.Member, *, reason="Aucune raison fournie"):
    """Softban (ban puis unban pour supprimer messages)"""
    await member.ban(reason=reason, delete_message_days=7)
    await member.guild.unban(member)
    await ctx.send(f"✅ {member.mention} a été softban. Raison: {reason}")

@bot.command(name="addword")
@commands.has_permissions(administrator=True)
async def addword(ctx, *, word):
    """Ajoute un mot à la liste des mots interdits"""
    guild_id = str(ctx.guild.id)
    if guild_id not in data["guild_config"]:
        data["guild_config"][guild_id] = {}
    if "banned_words" not in data["guild_config"][guild_id]:
        data["guild_config"][guild_id]["banned_words"] = []
    
    data["guild_config"][guild_id]["banned_words"].append(word.lower())
    save_data()
    await ctx.send(f"✅ Mot `{word}` ajouté à la liste des mots interdits.")

@bot.command(name="removeword")
@commands.has_permissions(administrator=True)
async def removeword(ctx, *, word):
    """Retire un mot de la liste des mots interdits"""
    guild_id = str(ctx.guild.id)
    if guild_id in data["guild_config"] and "banned_words" in data["guild_config"][guild_id]:
        if word.lower() in data["guild_config"][guild_id]["banned_words"]:
            data["guild_config"][guild_id]["banned_words"].remove(word.lower())
            save_data()
            await ctx.send(f"✅ Mot `{word}` retiré de la liste.")
        else:
            await ctx.send(f"❌ Le mot `{word}` n'est pas dans la liste.")
    else:
        await ctx.send("❌ Aucun mot banni configuré.")

@bot.command(name="listwords")
@commands.has_permissions(administrator=True)
async def listwords(ctx):
    """Liste les mots interdits"""
    guild_id = str(ctx.guild.id)
    if guild_id in data["guild_config"] and "banned_words" in data["guild_config"][guild_id]:
        words = data["guild_config"][guild_id]["banned_words"]
        if words:
            await ctx.send(f"🚫 Mots interdits: {', '.join(words)}")
        else:
            await ctx.send("✅ Aucun mot interdit.")
    else:
        await ctx.send("✅ Aucun mot interdit.")

@bot.command(name="automod")
@commands.has_permissions(administrator=True)
async def automod(ctx, feature: str, status: str):
    """Active/désactive l'auto-modération (spam/links/mentions)"""
    guild_id = str(ctx.guild.id)
    if guild_id not in data["guild_config"]:
        data["guild_config"][guild_id] = {}
    if "automod" not in data["guild_config"][guild_id]:
        data["guild_config"][guild_id]["automod"] = {}
    
    if feature.lower() in ["spam", "links", "mentions"]:
        data["guild_config"][guild_id]["automod"][feature.lower()] = status.lower() == "on"
        save_data()
        await ctx.send(f"✅ Auto-modération {feature}: {'activée' if status.lower() == 'on' else 'désactivée'}")
    else:
        await ctx.send("❌ Fonctionnalités disponibles: spam, links, mentions")

@bot.event
async def on_message(message):
    if message.author.bot:
        return
    
    guild_id = str(message.guild.id) if message.guild else None
    
    # Commandes personnalisées
    if guild_id and guild_id in data["guild_config"]:
        config = data["guild_config"][guild_id]
        
        if "custom_commands" in config:
            prefix = config.get("prefix", "!")
            if message.content.startswith(prefix):
                cmd_name = message.content[len(prefix):].split()[0]
                if cmd_name in config["custom_commands"]:
                    await message.channel.send(config["custom_commands"][cmd_name])
                    return
    
    # Auto-modération des mots bannis (AVEC EXCEPTION)
    if guild_id and guild_id in data["guild_config"]:
        config = data["guild_config"][guild_id]
        
        # Liste des commandes exemptées du filtre
        exempt_commands = ["addword", "removeword", "listwords"]
        
        # Vérifier si c'est une commande exemptée
        is_exempt = False
        if message.content.startswith("!"):
            cmd_name = message.content[1:].split()[0]
            if cmd_name in exempt_commands:
                is_exempt = True
        
        # Vérifier les mots interdits SEULEMENT si pas une commande exemptée
        if not is_exempt and "banned_words" in config:
            content_lower = message.content.lower()
            for word in config["banned_words"]:
                if word in content_lower:
                    await message.delete()
                    await message.channel.send(f"{message.author.mention} ⚠️ Ce mot est interdit!", delete_after=5)
                    return
        
        # Auto-modération
        if "automod" in config:
            automod = config["automod"]
            
            # Anti-spam (messages répétés)
            if automod.get("spam", False):
                if not hasattr(bot, "spam_tracker"):
                    bot.spam_tracker = {}
                user_id = str(message.author.id)
                if user_id not in bot.spam_tracker:
                    bot.spam_tracker[user_id] = []
                bot.spam_tracker[user_id].append(message.content)
                if len(bot.spam_tracker[user_id]) > 5:
                    bot.spam_tracker[user_id].pop(0)
                if len(set(bot.spam_tracker[user_id])) == 1 and len(bot.spam_tracker[user_id]) == 5:
                    await message.delete()
                    await message.channel.send(f"{message.author.mention} ⚠️ Arrête le spam!", delete_after=5)
                    return
            
            # Anti-liens
            if automod.get("links", False):
                if "http://" in message.content or "https://" in message.content:
                    await message.delete()
                    await message.channel.send(f"{message.author.mention} ⚠️ Les liens sont interdits!", delete_after=5)
                    return
            
            # Anti-mass mentions
            if automod.get("mentions", False):
                if len(message.mentions) > 5:
                    await message.delete()
                    await message.channel.send(f"{message.author.mention} ⚠️ Trop de mentions!", delete_after=5)
                    return
    
    await bot.process_commands(message)

# ==================== UTILITAIRES ====================

@bot.command(name="userinfo")
async def userinfo(ctx, member: discord.Member = None):
    """Affiche les infos d'un utilisateur"""
    if member is None:
        member = ctx.author
    
    embed = discord.Embed(title=f"Informations sur {member.name}", color=member.color)
    embed.set_thumbnail(url=member.display_avatar.url)
    embed.add_field(name="ID", value=member.id, inline=True)
    embed.add_field(name="Pseudo", value=member.display_name, inline=True)
    embed.add_field(name="Bot", value="Oui" if member.bot else "Non", inline=True)
    embed.add_field(name="Compte créé le", value=member.created_at.strftime("%d/%m/%Y"), inline=True)
    embed.add_field(name="Rejoint le", value=member.joined_at.strftime("%d/%m/%Y"), inline=True)
    embed.add_field(name="Rôles", value=", ".join([role.mention for role in member.roles[1:]]) or "Aucun", inline=False)
    await ctx.send(embed=embed)

@bot.command(name="serverinfo")
async def serverinfo(ctx):
    """Affiche les infos du serveur"""
    guild = ctx.guild
    embed = discord.Embed(title=f"Informations sur {guild.name}", color=discord.Color.blue())
    if guild.icon:
        embed.set_thumbnail(url=guild.icon.url)
    embed.add_field(name="ID", value=guild.id, inline=True)
    embed.add_field(name="Propriétaire", value=guild.owner.mention, inline=True)
    embed.add_field(name="Créé le", value=guild.created_at.strftime("%d/%m/%Y"), inline=True)
    embed.add_field(name="Membres", value=guild.member_count, inline=True)
    embed.add_field(name="Salons", value=len(guild.channels), inline=True)
    embed.add_field(name="Rôles", value=len(guild.roles), inline=True)
    await ctx.send(embed=embed)

@bot.command(name="avatar")
async def avatar(ctx, member: discord.Member = None):
    """Affiche l'avatar d'un utilisateur"""
    if member is None:
        member = ctx.author
    embed = discord.Embed(title=f"Avatar de {member.name}", color=member.color)
    embed.set_image(url=member.display_avatar.url)
    await ctx.send(embed=embed)

@bot.command(name="ping")
async def ping(ctx):
    """Affiche la latence du bot"""
    latency = round(bot.latency * 1000)
    await ctx.send(f"🏓 Pong! Latence: {latency}ms")

@bot.command(name="poll")
@commands.has_permissions(manage_messages=True)
async def poll(ctx, question, *options):
    """Crée un sondage (max 10 options)"""
    if len(options) > 10:
        await ctx.send("❌ Maximum 10 options!")
        return
    if len(options) < 2:
        await ctx.send("❌ Minimum 2 options!")
        return
    
    embed = discord.Embed(title="📊 Sondage", description=question, color=discord.Color.blue())
    reactions = ['1️⃣', '2️⃣', '3️⃣', '4️⃣', '5️⃣', '6️⃣', '7️⃣', '8️⃣', '9️⃣', '🔟']
    
    for i, option in enumerate(options):
        embed.add_field(name=f"{reactions[i]} Option {i+1}", value=option, inline=False)
    
    msg = await ctx.send(embed=embed)
    for i in range(len(options)):
        await msg.add_reaction(reactions[i])

@bot.command(name="remind")
async def remind(ctx, time: int, unit: str, *, message):
    """Rappel dans X temps (ex: !remind 30 m faire quelque chose)"""
    units = {"s": 1, "m": 60, "h": 3600, "d": 86400}
    if unit not in units:
        await ctx.send("❌ Unité invalide! Utilise: s, m, h, d")
        return
    
    seconds = time * units[unit]
    await ctx.send(f"⏰ Rappel programmé dans {time}{unit}!")
    await asyncio.sleep(seconds)
    await ctx.send(f"{ctx.author.mention} Rappel: {message}")

@bot.command(name="timer")
async def timer(ctx, seconds: int):
    """Compte à rebours"""
    msg = await ctx.send(f"⏲️ Timer: {seconds}s")
    for i in range(seconds, 0, -1):
        await msg.edit(content=f"⏲️ Timer: {i}s")
        await asyncio.sleep(1)
    await msg.edit(content="⏰ Temps écoulé!")

@bot.command(name="say")
@commands.has_permissions(manage_messages=True)
async def say(ctx, *, message):
    """Le bot répète un message"""
    await ctx.message.delete()
    await ctx.send(message)

# ==================== MUSIQUE (Basique - nécessite youtube-dl) ====================

@bot.command(name="play")
async def play(ctx, *, query):
    """Joue de la musique (nécessite youtube-dl)"""
    await ctx.send("🎵 Fonction musique en cours de développement. Nécessite youtube-dl et FFmpeg.")

@bot.command(name="pause")
async def pause(ctx):
    """Met en pause la musique"""
    await ctx.send("⏸️ Fonction musique en cours de développement.")

@bot.command(name="resume")
async def resume(ctx):
    """Reprend la musique"""
    await ctx.send("▶️ Fonction musique en cours de développement.")

@bot.command(name="stop")
async def stop(ctx):
    """Arrête la musique"""
    await ctx.send("⏹️ Fonction musique en cours de développement.")

@bot.command(name="skip")
async def skip(ctx):
    """Passe à la chanson suivante"""
    await ctx.send("⏭️ Fonction musique en cours de développement.")

@bot.command(name="queue")
async def queue(ctx):
    """Affiche la file d'attente"""
    await ctx.send("📜 File d'attente vide.")

@bot.command(name="nowplaying")
async def nowplaying(ctx):
    """Affiche la chanson en cours"""
    await ctx.send("🎵 Aucune musique en cours.")

@bot.command(name="volume")
async def volume(ctx, vol: int):
    """Change le volume (0-100)"""
    await ctx.send(f"🔊 Volume: {vol}%")

@bot.command(name="loop")
async def loop(ctx):
    """Active/désactive la répétition"""
    await ctx.send("🔁 Répétition activée/désactivée.")

@bot.command(name="shuffle")
async def shuffle(ctx):
    """Mélange la file d'attente"""
    await ctx.send("🔀 File d'attente mélangée.")

# ==================== GESTION SERVEUR ====================

@bot.command(name="setwelcome")
@commands.has_permissions(administrator=True)
async def setwelcome(ctx, channel: discord.TextChannel, *, message):
    """Configure le message de bienvenue"""
    guild_id = str(ctx.guild.id)
    if guild_id not in data["guild_config"]:
        data["guild_config"][guild_id] = {}
    data["guild_config"][guild_id]["welcome_channel"] = channel.id
    data["guild_config"][guild_id]["welcome_message"] = message
    save_data()
    await ctx.send(f"✅ Message de bienvenue configuré dans {channel.mention}")

@bot.event
async def on_member_join(member):
    """Message de bienvenue automatique"""
    guild_id = str(member.guild.id)
    if guild_id in data["guild_config"]:
        config = data["guild_config"][guild_id]
        if "welcome_channel" in config:
            channel = member.guild.get_channel(config["welcome_channel"])
            if channel:
                message = config["welcome_message"].replace("{user}", member.mention).replace("{server}", member.guild.name)
                await channel.send(message)

@bot.command(name="setgoodbye")
@commands.has_permissions(administrator=True)
async def setgoodbye(ctx, channel: discord.TextChannel, *, message):
    """Configure le message de départ"""
    guild_id = str(ctx.guild.id)
    if guild_id not in data["guild_config"]:
        data["guild_config"][guild_id] = {}
    data["guild_config"][guild_id]["goodbye_channel"] = channel.id
    data["guild_config"][guild_id]["goodbye_message"] = message
    save_data()
    await ctx.send(f"✅ Message de départ configuré dans {channel.mention}")

@bot.event
async def on_member_remove(member):
    """Message de départ automatique"""
    guild_id = str(member.guild.id)
    if guild_id in data["guild_config"]:
        config = data["guild_config"][guild_id]
        if "goodbye_channel" in config:
            channel = member.guild.get_channel(config["goodbye_channel"])
            if channel:
                message = config["goodbye_message"].replace("{user}", member.name).replace("{server}", member.guild.name)
                await channel.send(message)

@bot.command(name="autorole")
@commands.has_permissions(administrator=True)
async def autorole(ctx, role: discord.Role):
    """Configure un rôle auto pour les nouveaux membres"""
    guild_id = str(ctx.guild.id)
    if guild_id not in data["guild_config"]:
        data["guild_config"][guild_id] = {}
    data["guild_config"][guild_id]["autorole"] = role.id
    save_data()
    await ctx.send(f"✅ Rôle automatique configuré: {role.mention}")

@bot.command(name="giveaway")
@commands.has_permissions(administrator=True)
async def giveaway(ctx, duration: int, winners: int, *, prize):
    """Lance un giveaway (durée en minutes)"""
    embed = discord.Embed(title="🎉 GIVEAWAY 🎉", description=f"**Prix:** {prize}\n**Gagnants:** {winners}\n**Durée:** {duration} minutes\n\nRéagis avec 🎉 pour participer!", color=discord.Color.gold())
    embed.set_footer(text=f"Organisé par {ctx.author.name}")
    msg = await ctx.send(embed=embed)
    await msg.add_reaction("🎉")
    
    await asyncio.sleep(duration * 60)
    
    msg = await ctx.channel.fetch_message(msg.id)
    users = []
    for reaction in msg.reactions:
        if str(reaction.emoji) == "🎉":
            async for user in reaction.users():
                if not user.bot:
                    users.append(user)
    
    if len(users) < winners:
        await ctx.send("❌ Pas assez de participants!")
        return
    
    winners_list = random.sample(users, winners)
    await ctx.send(f"🎉 Félicitations {', '.join([w.mention for w in winners_list])}! Vous avez gagné: **{prize}**")

@bot.command(name="announce")
@commands.has_permissions(administrator=True)
async def announce(ctx, channel: discord.TextChannel, *, message):
    """Fait une annonce dans un salon"""
    embed = discord.Embed(title="📢 Annonce", description=message, color=discord.Color.blue())
    embed.set_footer(text=f"Par {ctx.author.name}")
    await channel.send(embed=embed)
    await ctx.send(f"✅ Annonce envoyée dans {channel.mention}")

@bot.command(name="embed")
@commands.has_permissions(administrator=True)
async def create_embed(ctx, title, *, description):
    """Crée un embed personnalisé"""
    embed = discord.Embed(title=title, description=description, color=discord.Color.purple())
    await ctx.send(embed=embed)

@bot.command(name="ticket")
async def ticket(ctx):
    """Crée un ticket de support"""
    guild = ctx.guild
    category = discord.utils.get(guild.categories, name="TICKETS")
    
    if not category:
        category = await guild.create_category("TICKETS")
    
    overwrites = {
        guild.default_role: discord.PermissionOverwrite(read_messages=False),
        ctx.author: discord.PermissionOverwrite(read_messages=True, send_messages=True),
        guild.me: discord.PermissionOverwrite(read_messages=True, send_messages=True)
    }
    
    channel = await category.create_text_channel(f"ticket-{ctx.author.name}", overwrites=overwrites)
    
    embed = discord.Embed(title="🎫 Ticket créé", description=f"Bienvenue {ctx.author.mention}!\nUn staff va bientôt te répondre.\nUtilise `!closeticket` pour fermer ce ticket.", color=discord.Color.green())
    await channel.send(embed=embed)
    await ctx.send(f"✅ Ticket créé: {channel.mention}", delete_after=10)

@bot.command(name="closeticket")
@commands.has_permissions(manage_channels=True)
async def closeticket(ctx):
    """Ferme un ticket"""
    if "ticket-" in ctx.channel.name:
        await ctx.send("🗑️ Fermeture du ticket dans 5 secondes...")
        await asyncio.sleep(5)
        await ctx.channel.delete()
    else:
        await ctx.send("❌ Cette commande ne fonctionne que dans un ticket!")

@bot.command(name="reactionrole")
@commands.has_permissions(administrator=True)
async def reactionrole(ctx, message_id: int, emoji, role: discord.Role):
    """Configure un rôle par réaction"""
    try:
        message = await ctx.channel.fetch_message(message_id)
        await message.add_reaction(emoji)
        
        guild_id = str(ctx.guild.id)
        if guild_id not in data["guild_config"]:
            data["guild_config"][guild_id] = {}
        if "reaction_roles" not in data["guild_config"][guild_id]:
            data["guild_config"][guild_id]["reaction_roles"] = {}
        
        key = f"{message_id}:{emoji}"
        data["guild_config"][guild_id]["reaction_roles"][key] = role.id
        save_data()
        
        await ctx.send(f"✅ Rôle par réaction configuré: {emoji} = {role.mention}")
    except:
        await ctx.send("❌ Message introuvable!")

@bot.event
async def on_raw_reaction_add(payload):
    """Donne le rôle quand une réaction est ajoutée"""
    if payload.member.bot:
        return
    
    guild_id = str(payload.guild_id)
    if guild_id in data["guild_config"] and "reaction_roles" in data["guild_config"][guild_id]:
        key = f"{payload.message_id}:{payload.emoji}"
        if key in data["guild_config"][guild_id]["reaction_roles"]:
            guild = bot.get_guild(payload.guild_id)
            role = guild.get_role(data["guild_config"][guild_id]["reaction_roles"][key])
            if role:
                await payload.member.add_roles(role)

@bot.event
async def on_raw_reaction_remove(payload):
    """Retire le rôle quand une réaction est retirée"""
    guild_id = str(payload.guild_id)
    if guild_id in data["guild_config"] and "reaction_roles" in data["guild_config"][guild_id]:
        key = f"{payload.message_id}:{payload.emoji}"
        if key in data["guild_config"][guild_id]["reaction_roles"]:
            guild = bot.get_guild(payload.guild_id)
            member = guild.get_member(payload.user_id)
            role = guild.get_role(data["guild_config"][guild_id]["reaction_roles"][key])
            if role and member:
                await member.remove_roles(role)

@bot.command(name="serverstats")
@commands.has_permissions(administrator=True)
async def serverstats(ctx):
    """Affiche les statistiques du serveur"""
    guild = ctx.guild
    
    total_members = guild.member_count
    bots = len([m for m in guild.members if m.bot])
    humans = total_members - bots
    online = len([m for m in guild.members if m.status != discord.Status.offline])
    
    text_channels = len(guild.text_channels)
    voice_channels = len(guild.voice_channels)
    categories = len(guild.categories)
    
    embed = discord.Embed(title=f"📊 Statistiques de {guild.name}", color=discord.Color.blue())
    embed.add_field(name="👥 Membres", value=f"Total: {total_members}\nHumains: {humans}\nBots: {bots}\nEn ligne: {online}", inline=True)
    embed.add_field(name="📢 Salons", value=f"Texte: {text_channels}\nVocal: {voice_channels}\nCatégories: {categories}", inline=True)
    embed.add_field(name="🎭 Rôles", value=len(guild.roles), inline=True)
    embed.add_field(name="😀 Emojis", value=len(guild.emojis), inline=True)
    embed.add_field(name="🚀 Boosts", value=f"Niveau {guild.premium_tier}\n{guild.premium_subscription_count} boosts", inline=True)
    
    if guild.icon:
        embed.set_thumbnail(url=guild.icon.url)
    
    await ctx.send(embed=embed)

@bot.command(name="invitetracker")
@commands.has_permissions(administrator=True)
async def invitetracker(ctx, status: str):
    """Active/désactive le suivi des invitations"""
    guild_id = str(ctx.guild.id)
    if guild_id not in data["guild_config"]:
        data["guild_config"][guild_id] = {}
    
    data["guild_config"][guild_id]["track_invites"] = status.lower() == "on"
    save_data()
    
    await ctx.send(f"✅ Suivi des invitations: {'activé' if status.lower() == 'on' else 'désactivé'}")

# ==================== PERSONNALISATION ====================

@bot.command(name="setprefix")
@commands.has_permissions(administrator=True)
async def setprefix(ctx, prefix):
    """Change le préfixe du bot"""
    guild_id = str(ctx.guild.id)
    if guild_id not in data["guild_config"]:
        data["guild_config"][guild_id] = {}
    data["guild_config"][guild_id]["prefix"] = prefix
    save_data()
    bot.command_prefix = prefix
    await ctx.send(f"✅ Préfixe changé en: {prefix}")

@bot.command(name="disable")
@commands.has_permissions(administrator=True)
async def disable(ctx, command_name):
    """Désactive une commande"""
    command = bot.get_command(command_name)
    if command:
        command.enabled = False
        await ctx.send(f"✅ Commande `{command_name}` désactivée.")
    else:
        await ctx.send("❌ Commande introuvable.")

@bot.command(name="enable")
@commands.has_permissions(administrator=True)
async def enable(ctx, command_name):
    """Active une commande"""
    command = bot.get_command(command_name)
    if command:
        command.enabled = True
        await ctx.send(f"✅ Commande `{command_name}` activée.")
    else:
        await ctx.send("❌ Commande introuvable.")

@bot.command(name="setlang")
@commands.has_permissions(administrator=True)
async def setlang(ctx, lang: str):
    """Change la langue du bot (fr/en)"""
    guild_id = str(ctx.guild.id)
    if guild_id not in data["guild_config"]:
        data["guild_config"][guild_id] = {}
    
    if lang.lower() in ["fr", "en"]:
        data["guild_config"][guild_id]["language"] = lang.lower()
        save_data()
        await ctx.send(f"✅ Langue du bot: {lang.upper()}")
    else:
        await ctx.send("❌ Langues disponibles: fr, en")

@bot.command(name="customcmd")
@commands.has_permissions(administrator=True)
async def customcmd(ctx, name: str, *, response):
    """Crée une commande personnalisée"""
    guild_id = str(ctx.guild.id)
    if guild_id not in data["guild_config"]:
        data["guild_config"][guild_id] = {}
    if "custom_commands" not in data["guild_config"][guild_id]:
        data["guild_config"][guild_id]["custom_commands"] = {}
    
    data["guild_config"][guild_id]["custom_commands"][name] = response
    save_data()
    await ctx.send(f"✅ Commande personnalisée `!{name}` créée!")

@bot.command(name="delcustomcmd")
@commands.has_permissions(administrator=True)
async def delcustomcmd(ctx, name: str):
    """Supprime une commande personnalisée"""
    guild_id = str(ctx.guild.id)
    if guild_id in data["guild_config"] and "custom_commands" in data["guild_config"][guild_id]:
        if name in data["guild_config"][guild_id]["custom_commands"]:
            del data["guild_config"][guild_id]["custom_commands"][name]
            save_data()
            await ctx.send(f"✅ Commande `!{name}` supprimée!")
        else:
            await ctx.send("❌ Cette commande n'existe pas!")
    else:
        await ctx.send("❌ Aucune commande personnalisée!")

@bot.command(name="listcustomcmds")
async def listcustomcmds(ctx):
    """Liste les commandes personnalisées"""
    guild_id = str(ctx.guild.id)
    if guild_id in data["guild_config"] and "custom_commands" in data["guild_config"][guild_id]:
        cmds = data["guild_config"][guild_id]["custom_commands"]
        if cmds:
            await ctx.send(f"📜 Commandes personnalisées: {', '.join([f'!{cmd}' for cmd in cmds.keys()])}")
        else:
            await ctx.send("✅ Aucune commande personnalisée.")
    else:
        await ctx.send("✅ Aucune commande personnalisée.")

@bot.command(name="filterconfig")
@commands.has_permissions(administrator=True)
async def filterconfig(ctx):
    """Affiche la configuration des filtres"""
    guild_id = str(ctx.guild.id)
    config = data["guild_config"].get(guild_id, {})
    
    embed = discord.Embed(title="⚙️ Configuration des filtres", color=discord.Color.blue())
    
    banned_words = config.get("banned_words", [])
    embed.add_field(name="🚫 Mots interdits", value=f"{len(banned_words)} mots" if banned_words else "Aucun", inline=False)
    
    automod = config.get("automod", {})
    embed.add_field(name="🤖 Auto-modération", 
                   value=f"Spam: {'✅' if automod.get('spam') else '❌'}\nLiens: {'✅' if automod.get('links') else '❌'}\nMentions: {'✅' if automod.get('mentions') else '❌'}", 
                   inline=False)
    
    await ctx.send(embed=embed)

@bot.command(name="setlogs")
@commands.has_permissions(administrator=True)
async def setlogs(ctx, channel: discord.TextChannel):
    """Configure le salon de logs"""
    guild_id = str(ctx.guild.id)
    if guild_id not in data["guild_config"]:
        data["guild_config"][guild_id] = {}
    data["guild_config"][guild_id]["logs_channel"] = channel.id
    save_data()
    await ctx.send(f"✅ Salon de logs configuré: {channel.mention}")

async def log_action(guild, action_type, description, color):
    """Envoie un log dans le salon de logs"""
    guild_id = str(guild.id)
    if guild_id in data["guild_config"] and "logs_channel" in data["guild_config"][guild_id]:
        channel = guild.get_channel(data["guild_config"][guild_id]["logs_channel"])
        if channel:
            embed = discord.Embed(title=f"📋 {action_type}", description=description, color=color, timestamp=datetime.now())
            await channel.send(embed=embed)

@bot.event
async def on_member_ban(guild, user):
    """Log les bans"""
    await log_action(guild, "Membre banni", f"{user.mention} ({user.name}) a été banni.", discord.Color.red())

@bot.event
async def on_member_unban(guild, user):
    """Log les unbans"""
    await log_action(guild, "Membre débanni", f"{user.name} a été débanni.", discord.Color.green())

@bot.event
async def on_message_delete(message):
    """Log les messages supprimés"""
    if message.author.bot:
        return
    await log_action(message.guild, "Message supprimé", f"Message de {message.author.mention} supprimé dans {message.channel.mention}:\n{message.content[:100]}", discord.Color.orange())

@bot.event
async def on_message_edit(before, after):
    """Log les messages édités"""
    if before.author.bot or before.content == after.content:
        return
    await log_action(before.guild, "Message édité", f"Message de {before.author.mention} édité dans {before.channel.mention}:\nAvant: {before.content[:50]}\nAprès: {after.content[:50]}", discord.Color.blue())

# ==================== SOCIAL ====================

@bot.command(name="marry")
async def marry(ctx, member: discord.Member):
    """Propose le mariage à quelqu'un"""
    if member == ctx.author:
        await ctx.send("❌ Tu ne peux pas t'épouser toi-même!")
        return
    
    msg = await ctx.send(f"{member.mention}, {ctx.author.mention} te propose le mariage! Réagis avec ✅ pour accepter.")
    await msg.add_reaction("✅")
    
    def check(reaction, user):
        return user == member and str(reaction.emoji) == '✅' and reaction.message.id == msg.id
    
    try:
        await bot.wait_for('reaction_add', timeout=60.0, check=check)
        data["marriages"][str(ctx.author.id)] = str(member.id)
        data["marriages"][str(member.id)] = str(ctx.author.id)
        save_data()
        await ctx.send(f"💍 {ctx.author.mention} et {member.mention} sont maintenant mariés! Félicitations!")
    except asyncio.TimeoutError:
        await ctx.send("❌ Pas de réponse... Mariage annulé.")

@bot.command(name="divorce")
async def divorce(ctx):
    """Divorce de ton partenaire"""
    user_id = str(ctx.author.id)
    if user_id not in data["marriages"]:
        await ctx.send("❌ Tu n'es pas marié(e)!")
        return
    
    partner_id = data["marriages"][user_id]
    del data["marriages"][user_id]
    del data["marriages"][partner_id]
    save_data()
    await ctx.send(f"💔 {ctx.author.mention} a divorcé...")

@bot.command(name="profile")
async def profile(ctx, member: discord.Member = None):
    """Affiche le profil d'un utilisateur"""
    if member is None:
        member = ctx.author
    
    user_id = str(member.id)
    profile_data = data["user_profiles"].get(user_id, {})
    
    embed = discord.Embed(title=f"Profil de {member.name}", color=member.color)
    embed.set_thumbnail(url=member.display_avatar.url)
    embed.add_field(name="Bio", value=profile_data.get("bio", "Aucune bio"), inline=False)
    
    if user_id in data["marriages"]:
        partner = await bot.fetch_user(int(data["marriages"][user_id]))
        embed.add_field(name="💍 Marié(e) avec", value=partner.name, inline=False)
    
    rep = data["reputation"].get(user_id, 0)
    embed.add_field(name="⭐ Réputation", value=rep, inline=True)
    
    badges = profile_data.get("badges", [])
    if badges:
        embed.add_field(name="🏆 Badges", value="\n".join([f"🎖️ {b}" for b in badges]), inline=False)
    
    await ctx.send(embed=embed)

@bot.command(name="setbio")
async def setbio(ctx, *, bio):
    """Définit ta bio"""
    user_id = str(ctx.author.id)
    if user_id not in data["user_profiles"]:
        data["user_profiles"][user_id] = {}
    data["user_profiles"][user_id]["bio"] = bio
    save_data()
    await ctx.send("✅ Bio mise à jour!")

@bot.command(name="rep")
async def rep(ctx, member: discord.Member):
    """Donne de la réputation à quelqu'un"""
    if member == ctx.author:
        await ctx.send("❌ Tu ne peux pas te donner de la réputation!")
        return
    
    user_id = str(member.id)
    if user_id not in data["reputation"]:
        data["reputation"][user_id] = 0
    data["reputation"][user_id] += 1
    save_data()
    await ctx.send(f"⭐ {member.mention} a reçu +1 réputation! Total: {data['reputation'][user_id]}")

@bot.command(name="hug")
async def hug(ctx, member: discord.Member):
    """Fais un câlin à quelqu'un"""
    await ctx.send(f"🤗 {ctx.author.mention} fait un câlin à {member.mention}!")

@bot.command(name="kiss")
async def kiss(ctx, member: discord.Member):
    """Embrasse quelqu'un"""
    await ctx.send(f"😘 {ctx.author.mention} embrasse {member.mention}!")

@bot.command(name="pat")
async def pat(ctx, member: discord.Member):
    """Tapote la tête de quelqu'un"""
    await ctx.send(f"👋 {ctx.author.mention} tapote la tête de {member.mention}!")

@bot.command(name="slap")
async def slap(ctx, member: discord.Member):
    """Gifle quelqu'un (pour rire)"""
    await ctx.send(f"👋💥 {ctx.author.mention} gifle {member.mention}!")

@bot.command(name="ship")
async def ship(ctx, member1: discord.Member, member2: discord.Member):
    """Calcule la compatibilité entre 2 personnes"""
    compatibility = random.randint(0, 100)
    await ctx.send(f"💕 Compatibilité entre {member1.name} et {member2.name}: {compatibility}%")

@bot.command(name="addbadge")
@commands.has_permissions(administrator=True)
async def addbadge(ctx, member: discord.Member, *, badge_name):
    """Donne un badge à un utilisateur"""
    user_id = str(member.id)
    if user_id not in data["user_profiles"]:
        data["user_profiles"][user_id] = {}
    if "badges" not in data["user_profiles"][user_id]:
        data["user_profiles"][user_id]["badges"] = []
    
    if badge_name not in data["user_profiles"][user_id]["badges"]:
        data["user_profiles"][user_id]["badges"].append(badge_name)
        save_data()
        await ctx.send(f"✅ Badge `{badge_name}` donné à {member.mention}!")
    else:
        await ctx.send(f"❌ {member.mention} possède déjà ce badge!")

@bot.command(name="removebadge")
@commands.has_permissions(administrator=True)
async def removebadge(ctx, member: discord.Member, *, badge_name):
    """Retire un badge à un utilisateur"""
    user_id = str(member.id)
    if user_id in data["user_profiles"] and "badges" in data["user_profiles"][user_id]:
        if badge_name in data["user_profiles"][user_id]["badges"]:
            data["user_profiles"][user_id]["badges"].remove(badge_name)
            save_data()
            await ctx.send(f"✅ Badge `{badge_name}` retiré à {member.mention}!")
        else:
            await ctx.send(f"❌ {member.mention} ne possède pas ce badge!")
    else:
        await ctx.send(f"❌ {member.mention} n'a aucun badge!")

@bot.command(name="badges")
async def badges(ctx, member: discord.Member = None):
    """Affiche les badges d'un utilisateur"""
    if member is None:
        member = ctx.author
    
    user_id = str(member.id)
    user_badges = data["user_profiles"].get(user_id, {}).get("badges", [])
    
    if user_badges:
        embed = discord.Embed(title=f"🏆 Badges de {member.name}", color=discord.Color.gold())
        embed.description = "\n".join([f"🎖️ {badge}" for badge in user_badges])
        await ctx.send(embed=embed)
    else:
        await ctx.send(f"{member.mention} n'a aucun badge.")

# ==================== INFORMATIONS ====================

@bot.command(name="help")
async def help_command(ctx, category: str = None):
    """Affiche l'aide du bot"""
    if category is None:
        embed = discord.Embed(title="📚 Menu d'aide", description="Voici les catégories disponibles:", color=discord.Color.blue())
        embed.add_field(name="🛡️ Modération", value="`!help moderation`", inline=True)
        embed.add_field(name="🔧 Utilitaires", value="`!help utils`", inline=True)
        embed.add_field(name="🎵 Musique", value="`!help music`", inline=True)
        embed.add_field(name="⚙️ Gestion", value="`!help admin`", inline=True)
        embed.add_field(name="👥 Social", value="`!help social`", inline=True)
        embed.add_field(name="ℹ️ Info", value="`!help info`", inline=True)
        await ctx.send(embed=embed)
    elif category == "moderation":
        embed = discord.Embed(title="🛡️ Commandes de modération", color=discord.Color.red())
        embed.add_field(name="!ban <membre> [raison]", value="Ban un membre", inline=False)
        embed.add_field(name="!kick <membre> [raison]", value="Kick un membre", inline=False)
        embed.add_field(name="!mute <membre> [durée] [raison]", value="Mute un membre (minutes)", inline=False)
        embed.add_field(name="!unmute <membre>", value="Unmute un membre", inline=False)
        embed.add_field(name="!clear [nombre]", value="Supprime des messages", inline=False)
        embed.add_field(name="!warn <membre> [raison]", value="Avertir un membre", inline=False)
        embed.add_field(name="!warnings [membre]", value="Voir les avertissements", inline=False)
        embed.add_field(name="!slowmode <secondes>", value="Active le slowmode", inline=False)
        embed.add_field(name="!lock / !unlock", value="Verrouille/Déverrouille un salon", inline=False)
        embed.add_field(name="!unban <user_id>", value="Unban un utilisateur", inline=False)
        embed.add_field(name="!softban <membre> [raison]", value="Softban (ban+unban)", inline=False)
        embed.add_field(name="!addword <mot>", value="Ajoute un mot interdit", inline=False)
        embed.add_field(name="!removeword <mot>", value="Retire un mot interdit", inline=False)
        embed.add_field(name="!listwords", value="Liste les mots interdits", inline=False)
        embed.add_field(name="!automod <spam/links/mentions> <on/off>", value="Active/désactive l'auto-modération", inline=False)
        await ctx.send(embed=embed)
    elif category == "utils":
        embed = discord.Embed(title="🔧 Commandes utilitaires", color=discord.Color.blue())
        embed.add_field(name="!userinfo [membre]", value="Infos sur un utilisateur", inline=False)
        embed.add_field(name="!serverinfo", value="Infos sur le serveur", inline=False)
        embed.add_field(name="!avatar [membre]", value="Affiche l'avatar", inline=False)
        embed.add_field(name="!ping", value="Latence du bot", inline=False)
        embed.add_field(name="!poll <question> <option1> <option2>...", value="Crée un sondage", inline=False)
        embed.add_field(name="!remind <temps> <unité> <message>", value="Rappel (ex: !remind 30 m faire qqch)", inline=False)
        embed.add_field(name="!timer <secondes>", value="Compte à rebours", inline=False)
        embed.add_field(name="!say <message>", value="Le bot répète un message", inline=False)
        await ctx.send(embed=embed)
    elif category == "music":
        embed = discord.Embed(title="🎵 Commandes musique", color=discord.Color.purple())
        embed.add_field(name="⚠️ En développement", value="Les commandes musique nécessitent youtube-dl et FFmpeg", inline=False)
        embed.add_field(name="!play <recherche>", value="Joue une musique", inline=False)
        embed.add_field(name="!pause / !resume", value="Met en pause / Reprend", inline=False)
        embed.add_field(name="!stop", value="Arrête la musique", inline=False)
        embed.add_field(name="!skip", value="Passe à la suivante", inline=False)
        embed.add_field(name="!queue", value="File d'attente", inline=False)
        embed.add_field(name="!nowplaying", value="Musique en cours", inline=False)
        embed.add_field(name="!volume <0-100>", value="Change le volume", inline=False)
        embed.add_field(name="!loop / !shuffle", value="Répétition / Mélange", inline=False)
        await ctx.send(embed=embed)
    elif category == "admin":
        embed = discord.Embed(title="⚙️ Commandes de gestion", color=discord.Color.gold())
        embed.add_field(name="!setwelcome <salon> <message>", value="Message de bienvenue ({user}, {server})", inline=False)
        embed.add_field(name="!setgoodbye <salon> <message>", value="Message de départ", inline=False)
        embed.add_field(name="!autorole <rôle>", value="Rôle auto pour nouveaux membres", inline=False)
        embed.add_field(name="!giveaway <durée> <gagnants> <prix>", value="Lance un giveaway (minutes)", inline=False)
        embed.add_field(name="!announce <salon> <message>", value="Fait une annonce", inline=False)
        embed.add_field(name="!embed <titre> <description>", value="Crée un embed", inline=False)
        embed.add_field(name="!ticket", value="Crée un ticket de support", inline=False)
        embed.add_field(name="!closeticket", value="Ferme un ticket", inline=False)
        embed.add_field(name="!reactionrole <msg_id> <emoji> <rôle>", value="Configure rôle par réaction", inline=False)
        embed.add_field(name="!serverstats", value="Statistiques du serveur", inline=False)
        embed.add_field(name="!invitetracker <on/off>", value="Suivi des invitations", inline=False)
        embed.add_field(name="!setprefix <préfixe>", value="Change le préfixe", inline=False)
        embed.add_field(name="!enable/disable <commande>", value="Active/désactive une commande", inline=False)
        embed.add_field(name="!setlang <fr/en>", value="Change la langue", inline=False)
        embed.add_field(name="!customcmd <nom> <réponse>", value="Crée une commande custom", inline=False)
        embed.add_field(name="!delcustomcmd <nom>", value="Supprime une commande custom", inline=False)
        embed.add_field(name="!listcustomcmds", value="Liste les commandes custom", inline=False)
        embed.add_field(name="!filterconfig", value="Config des filtres", inline=False)
        embed.add_field(name="!setlogs <salon>", value="Configure le salon de logs", inline=False)
        await ctx.send(embed=embed)
    elif category == "social":
        embed = discord.Embed(title="👥 Commandes sociales", color=discord.Color.pink())
        embed.add_field(name="!marry <membre>", value="Propose le mariage", inline=False)
        embed.add_field(name="!divorce", value="Divorce", inline=False)
        embed.add_field(name="!profile [membre]", value="Affiche un profil", inline=False)
        embed.add_field(name="!setbio <bio>", value="Définit ta bio", inline=False)
        embed.add_field(name="!rep <membre>", value="Donne de la réputation", inline=False)
        embed.add_field(name="!hug/kiss/pat/slap <membre>", value="Interactions", inline=False)
        embed.add_field(name="!ship <membre1> <membre2>", value="Compatibilité", inline=False)
        embed.add_field(name="!addbadge <membre> <nom>", value="Donne un badge (admin)", inline=False)
        embed.add_field(name="!removebadge <membre> <nom>", value="Retire un badge (admin)", inline=False)
        embed.add_field(name="!badges [membre]", value="Affiche les badges", inline=False)
        await ctx.send(embed=embed)
    elif category == "info":
        embed = discord.Embed(title="ℹ️ Commandes d'information", color=discord.Color.green())
        embed.add_field(name="!help [catégorie]", value="Affiche l'aide", inline=False)
        embed.add_field(name="!about", value="Infos sur le bot", inline=False)
        embed.add_field(name="!invite", value="Lien d'invitation", inline=False)
        embed.add_field(name="!support", value="Serveur de support", inline=False)
        embed.add_field(name="!changelog", value="Dernières mises à jour", inline=False)
        await ctx.send(embed=embed)
    else:
        await ctx.send("❌ Catégorie invalide! Utilise `!help` pour voir les catégories disponibles.")

@bot.command(name="about")
async def about(ctx):
    """Informations sur le bot"""
    embed = discord.Embed(title="ℹ️ À propos du bot", description="Bot Discord multifonction créé avec discord.py", color=discord.Color.blue())
    embed.add_field(name="Version", value="1.0.0", inline=True)
    embed.add_field(name="Serveurs", value=len(bot.guilds), inline=True)
    embed.add_field(name="Utilisateurs", value=len(bot.users), inline=True)
    embed.add_field(name="Langage", value="Python 3", inline=True)
    embed.set_footer(text="Développé avec ❤️")
    await ctx.send(embed=embed)

@bot.command(name="invite")
async def invite(ctx):
    """Lien d'invitation du bot"""
    link = f"https://discord.com/api/oauth2/authorize?client_id={bot.user.id}&permissions=8&scope=bot"
    await ctx.send(f"🔗 Invite-moi sur ton serveur: {link}")

@bot.command(name="support")
async def support(ctx):
    """Serveur de support"""
    await ctx.send("💬 Serveur de support: [À configurer]")

@bot.command(name="changelog")
async def changelog(ctx):
    """Dernières mises à jour"""
    embed = discord.Embed(title="📝 Changelog", color=discord.Color.green())
    embed.add_field(name="Version 1.0.0", value="- Lancement du bot\n- Toutes les commandes de base", inline=False)
    await ctx.send(embed=embed)

# ==================== ÉVÉNEMENTS ====================

@bot.event
async def on_ready():
    load_data()
    print(f"✅ Bot connecté en tant que {bot.user}")
    await bot.change_presence(activity=discord.Game(name="!help"))

@bot.event
async def on_command_error(ctx, error):
    if isinstance(error, commands.MissingPermissions):
        await ctx.send("❌ Tu n'as pas les permissions nécessaires!")
    elif isinstance(error, commands.MissingRequiredArgument):
        await ctx.send("❌ Il manque des arguments! Utilise `!help` pour plus d'infos.")
    elif isinstance(error, commands.CommandNotFound):
        pass
    else:
        await ctx.send(f"❌ Une erreur est survenue: {error}")

# ==================== LANCEMENT DU BOT ====================

if __name__ == "__main__":
    TOKEN = "MTQ1NzEwNjA5MzE2MjQ5NjE1Ng.GcEc1e.oSn1Ff0sMV3YYB_URJlEcCyWZHJvYOPdqbKpgk"
    bot.run(TOKEN)