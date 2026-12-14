import os
import threading
import discord
from discord import app_commands
from discord.ext import commands
from flask import Flask

# --- CONFIGURACIÓN DE ID (Reemplaza con el tuyo) ---
ID_CANAL_BIENVENIDA = 1579961283195838575  # Pega aquí el ID de bienvenidas

# --- SERVIDOR WEB PARA MANTENER EL BOT 24/7 ---
app = Flask('')

@app.route('/')
def home():
    return "Bot encendido y funcionando 24/7"

def run_web():
    port = int(os.environ.get("PORT", 8000))
    app.run(host='0.0.0.0', port=port)

# --- CONFIGURACIÓN DEL BOT ---
intents = discord.Intents.all()

class MiBot(commands.Bot):
    def __init__(self):
        super().__init__(command_prefix="!", intents=intents)

    async def setup_hook(self):
        await self.tree.sync()
        print(f"Comandos Slash sincronizados para {self.user}")

bot = MiBot()

@bot.event
async def on_ready():
    print(f"✅ Conectado como {bot.user}")
    await bot.change_presence(activity=discord.Game(name="Atendiendo el servidor"))

# --- BIENVENIDAS ---
@bot.event
async def on_member_join(member):
    canal = bot.get_channel(ID_CANAL_BIENVENIDA)
    if canal:
        embed = discord.Embed(
            title="👋 ¡Nuevo miembro en el servidor!",
            description=f"Bienvenido/a {member.mention} a **{member.guild.name}**.\nContigo ya somos **{member.guild.member_count}** miembros.",
            color=discord.Color.green()
        )
        embed.set_thumbnail(url=member.display_avatar.url)
        await canal.send(embed=embed)

# --- UTILIDADES BÁSICAS (SLASH COMMANDS) ---
@bot.tree.command(name="ping", description="Revisa si el bot está activo y su velocidad")
async def ping(interaction: discord.Interaction):
    latencia = round(bot.latency * 1000)
    await interaction.response.send_message(f"🏓 ¡Pong! Latencia: **{latencia}ms**", ephemeral=True)

@bot.tree.command(name="embed", description="Envía un anuncio bonito como el bot")
@app_commands.describe(titulo="Título del aviso", mensaje="Contenido del aviso")
async def embed_cmd(interaction: discord.Interaction, titulo: str, mensaje: str):
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("❌ Solo administradores pueden usar esto.", ephemeral=True)
        return
    embed = discord.Embed(title=titulo, description=mensaje, color=discord.Color.blue())
    await interaction.channel.send(embed=embed)
    await interaction.response.send_message("✅ Anuncio enviado.", ephemeral=True)

# --- ENCENDIDO ---
if __name__ == "__main__":
    threading.Thread(target=run_web).start()
    TOKEN = os.environ.get("DISCORD_TOKEN")
    bot.run(TOKEN)
