import os
import threading
from datetime import timedelta
import discord
from discord import app_commands
from discord.ext import commands
from flask import Flask

# --- CONFIGURACIÓN DE IDs (Reemplaza con los tuyos) ---
ID_CANAL_BIENVENIDA = 1579961283195838575  # Pega aquí el ID de bienvenidas
ID_AUTOROL = 1579957734101753856           # Pega aquí el ID del rol automático (o pon 0 para desactivarlo)

# --- RESPUESTAS AUTOMÁTICAS (Edita los textos a tu gusto) ---
RESPUESTAS_AUTO = {
    "precio": "💸 Consulta nuestros precios y catálogo actualizado en el canal de productos o abre un ticket de pedido.",
    "precios": "💸 Consulta nuestros precios y catálogo actualizado en el canal de productos o abre un ticket de pedido.",
    "pago": "💳 Aceptamos PayPal, Transferencia y Cripto. Abre un ticket para coordinar tu compra.",
    "pagos": "💳 Aceptamos PayPal, Transferencia y Cripto. Abre un ticket para coordinar tu compra.",
    "comprar": "🛒 Para realizar un pedido, dirígete a nuestro canal de soporte y abre un ticket.",
    "pedido": "🛒 Para realizar un pedido, dirígete a nuestro canal de soporte y abre un ticket.",
    "soporte": "🛠️ ¿Necesitas asistencia? Abre un ticket en el canal correspondiente y nuestro equipo te atenderá."
}

# --- SERVIDOR WEB PARA MANTENER EL BOT 24/7 ---
app = Flask('')

@app.route('/')
def home():
    return "Bot Flawless encendido y funcionando 24/7"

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
    await bot.change_presence(activity=discord.Game(name="Atendiendo pedidos | Flawless"))

# --- BIENVENIDAS Y AUTOROL ---
@bot.event
async def on_member_join(member):
    # 1. Asignar Autorol si está configurado
    if ID_AUTOROL != 0:
        rol = member.guild.get_role(ID_AUTOROL)
        if rol:
            try:
                await member.add_roles(rol)
            except discord.Forbidden:
                print("⚠️ Error de permisos: Sube el rol del bot por encima del Autorol.")

    # 2. Enviar tarjeta de bienvenida
    canal = bot.get_channel(ID_CANAL_BIENVENIDA)
    if canal:
        embed = discord.Embed(
            title="👋 ¡Nuevo miembro en Flawless!",
            description=f"Bienvenido/a {member.mention} a **{member.guild.name}**.\nContigo ya somos **{member.guild.member_count}** miembros.",
            color=discord.Color.purple()
        )
        embed.set_thumbnail(url=member.display_avatar.url)
        await canal.send(embed=embed)

# --- RESPUESTAS AUTOMÁTICAS EN EL CHAT ---
@bot.event
async def on_message(message):
    if message.author.bot:
        return

    contenido = message.content.lower().split()
    for palabra, respuesta in RESPUESTAS_AUTO.items():
        if palabra in contenido:
            await message.reply(respuesta, mention_author=False)
            break

    await bot.process_commands(message)

# --- COMANDOS DE MODERACIÓN ---
@bot.tree.command(name="clear", description="Borra una cantidad de mensajes del canal")
@app_commands.describe(cantidad="Número de mensajes a borrar (1 a 100)")
async def clear(interaction: discord.Interaction, cantidad: int):
    if not interaction.user.guild_permissions.manage_messages:
        await interaction.response.send_message("❌ No tienes permiso para borrar mensajes.", ephemeral=True)
        return
    if cantidad < 1 or cantidad > 100:
        await interaction.response.send_message("⚠️ Indica un número entre 1 y 100.", ephemeral=True)
        return
    await interaction.response.defer(ephemeral=True)
    borrados = await interaction.channel.purge(limit=cantidad)
    await interaction.followup.send(f"🧹 Se borraron **{len(borrados)}** mensajes.", ephemeral=True)

@bot.tree.command(name="kick", description="Expulsa a un miembro del servidor")
@app_commands.describe(miembro="Usuario a expulsar", razon="Motivo de la expulsión")
async def kick(interaction: discord.Interaction, miembro: discord.Member, razon: str = "Sin motivo especificado"):
    if not interaction.user.guild_permissions.kick_members:
        await interaction.response.send_message("❌ No tienes permiso para expulsar miembros.", ephemeral=True)
        return
    await miembro.kick(reason=razon)
    await interaction.response.send_message(f"👢 **{miembro.name}** fue expulsado. Motivo: *{razon}*")

@bot.tree.command(name="ban", description="Banea permanentemente a un miembro del servidor")
@app_commands.describe(miembro="Usuario a banear", razon="Motivo del baneo")
async def ban(interaction: discord.Interaction, miembro: discord.Member, razon: str = "Sin motivo especificado"):
    if not interaction.user.guild_permissions.ban_members:
        await interaction.response.send_message("❌ No tienes permiso para banear miembros.", ephemeral=True)
        return
    await miembro.ban(reason=razon)
    await interaction.response.send_message(f"🔨 **{miembro.name}** fue baneado. Motivo: *{razon}*")

@bot.tree.command(name="timeout", description="Aísla temporalmente a un miembro (mute)")
@app_commands.describe(miembro="Usuario a silenciar", minutos="Duración en minutos", razon="Motivo")
async def timeout(interaction: discord.Interaction, miembro: discord.Member, minutos: int, razon: str = "Sin motivo especificado"):
    if not interaction.user.guild_permissions.moderate_members:
        await interaction.response.send_message("❌ No tienes permiso para aislar miembros.", ephemeral=True)
        return
    duracion = timedelta(minutes=minutos)
    await miembro.timeout(duracion, reason=razon)
    await interaction.response.send_message(f"⏳ **{miembro.name}** fue aislado por **{minutos} minutos**. Motivo: *{razon}*")

# --- UTILIDADES BÁSICAS ---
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
    embed = discord.Embed(title=titulo, description=mensaje, color=discord.Color.purple())
    await interaction.channel.send(embed=embed)
    await interaction.response.send_message("✅ Anuncio enviado.", ephemeral=True)

# --- ENCENDIDO ---
if __name__ == "__main__":
    threading.Thread(target=run_web).start()
    TOKEN = os.environ.get("DISCORD_TOKEN")
    bot.run(TOKEN)
