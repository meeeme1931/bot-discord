import os
import threading
import asyncio
from datetime import timedelta
import discord
from discord import app_commands
from discord.ext import commands
from flask import Flask

# --- CONFIGURACIÓN DE IDs (Reemplaza con los tuyos sin comillas) ---
ID_CANAL_BIENVENIDA = 1579961283195838575   # ID de tu canal de bienvenidas
ID_AUTOROL = 1579957734101753856            # ID del rol MIEMBRO
ID_ROL_STAFF = 123456789012345678          # ID del rol STAFF
ID_CATEGORIA_TICKETS = 1579960706680234164  # ID de la categoría donde se abrirán los tickets
ID_CANAL_RESENAS = 1579962265765941438      # ID del canal donde se publicarán las reseñas

# --- RESPUESTAS AUTOMÁTICAS ---
RESPUESTAS_AUTO = {
    "precio": "💸 Consulta nuestros precios y catálogo actualizado en el canal de productos o abre un ticket de pedido.",
    "precios": "💸 Consulta nuestros precios y catálogo actualizado en el canal de productos o abre un ticket de pedido.",
    "pago": "💳 Aceptamos PayPal, Transferencia y Cripto. Abre un ticket para coordinar tu compra.",
    "pagos": "💳 Aceptamos PayPal, Transferencia y Cripto. Abre un ticket para coordinar tu compra.",
    "comprar": "🛒 Para realizar un pedido, dirígete a nuestro canal de soporte y abre un ticket.",
    "pedido": "🛒 Para realizar un pedido, dirígete a nuestro canal de soporte y abre un ticket.",
    "soporte": "🛠️ ¿Necesitas asistencia? Abre un ticket en el canal correspondiente y nuestro equipo te atenderá."
}

# --- SERVIDOR WEB 24/7 ---
app = Flask('')

@app.route('/')
def home():
    return "Bot Flawless encendido y funcionando 24/7"

def run_web():
    port = int(os.environ.get("PORT", 8000))
    app.run(host='0.0.0.0', port=port)

# --- SISTEMA DE BOTONES PERSISTENTES PARA TICKETS ---
async def crear_canal_ticket(interaction: discord.Interaction, tipo: str):
    guild = interaction.guild
    usuario = interaction.user
    nombre_canal = f"{tipo}-{usuario.name}".lower().replace(" ", "-")[:25]

    # Evitar duplicados si ya tiene un ticket abierto
    for canal_existente in guild.text_channels:
        if canal_existente.name == nombre_canal:
            await interaction.response.send_message(
                f"⚠️ Ya tienes un ticket abierto aquí: {canal_existente.mention}",
                ephemeral=True
            )
            return

    categoria = guild.get_channel(ID_CATEGORIA_TICKETS)
    rol_staff = guild.get_role(ID_ROL_STAFF)

    permisos = {
        guild.default_role: discord.PermissionOverwrite(read_messages=False),
        usuario: discord.PermissionOverwrite(read_messages=True, send_messages=True, attach_files=True),
        guild.me: discord.PermissionOverwrite(read_messages=True, send_messages=True, manage_channels=True)
    }
    if rol_staff:
        permisos[rol_staff] = discord.PermissionOverwrite(read_messages=True, send_messages=True, attach_files=True)

    canal_ticket = await guild.create_text_channel(
        name=nombre_canal,
        category=categoria,
        overwrites=permisos
    )

    titulo = "🛒 Nuevo Ticket de Pedido" if tipo == "pedido" else "🛠️ Nuevo Ticket de Soporte"
    embed = discord.Embed(
        title=titulo,
        description=(
            f"Hola {usuario.mention}, bienvenido a tu canal privado de atención.\n\n"
            "• Describe detalladamente lo que necesitas.\n"
            "• Un miembro de nuestro equipo te atenderá en breve."
        ),
        color=discord.Color.purple()
    )
    mencion_staff = rol_staff.mention if rol_staff else ""
    await canal_ticket.send(content=f"{usuario.mention} {mencion_staff}", embed=embed, view=CerrarTicketView())
    await interaction.response.send_message(f"✅ Ticket creado: {canal_ticket.mention}", ephemeral=True)

class PanelTicketsView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Hacer Pedido", style=discord.ButtonStyle.success, emoji="🛒", custom_id="ticket_pedido")
    async def boton_pedido(self, interaction: discord.Interaction, button: discord.ui.Button):
        await crear_canal_ticket(interaction, "pedido")

    @discord.ui.button(label="Soporte General", style=discord.ButtonStyle.primary, emoji="🛠️", custom_id="ticket_soporte")
    async def boton_soporte(self, interaction: discord.Interaction, button: discord.ui.Button):
        await crear_canal_ticket(interaction, "soporte")

class CerrarTicketView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Cerrar Ticket", style=discord.ButtonStyle.danger, emoji="🔒", custom_id="cerrar_ticket")
    async def boton_cerrar(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message("🔒 Cerrando y eliminando este ticket en 5 segundos...")
        await asyncio.sleep(5)
        await interaction.channel.delete()

# --- CONFIGURACIÓN DEL BOT ---
intents = discord.Intents.all()

class MiBot(commands.Bot):
    def __init__(self):
        super().__init__(command_prefix="!", intents=intents)

    async def setup_hook(self):
        self.add_view(PanelTicketsView())
        self.add_view(CerrarTicketView())
        await self.tree.sync()
        print(f"Comandos y vistas sincronizados para {self.user}")

bot = MiBot()

@bot.event
async def on_ready():
    print(f"✅ Conectado como {bot.user}")
    await bot.change_presence(activity=discord.Game(name="Atendiendo pedidos | Flawless"))

# --- BIENVENIDAS Y AUTOROL ---
@bot.event
async def on_member_join(member):
    if ID_AUTOROL != 0:
        rol = member.guild.get_role(ID_AUTOROL)
        if rol:
            try:
                await member.add_roles(rol)
            except discord.Forbidden:
                print("⚠️ Error de permisos: Sube el rol del bot por encima del Autorol.")

    canal = bot.get_channel(ID_CANAL_BIENVENIDA)
    if canal:
        embed = discord.Embed(
            title="👋 ¡Nuevo miembro en Flawless!",
            description=f"Bienvenido/a {member.mention} a **{member.guild.name}**.\nContigo ya somos **{member.guild.member_count}** miembros.",
            color=discord.Color.purple()
        )
        embed.set_thumbnail(url=member.display_avatar.url)
        await canal.send(embed=embed)

# --- RESPUESTAS AUTOMÁTICAS ---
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

# --- COMANDO PARA ENVIAR EL PANEL DE TICKETS ---
@bot.tree.command(name="panel_tickets", description="Publica el mensaje con botones para abrir tickets")
@app_commands.describe(imagen_url="Enlace opcional de tu banner de Flawless")
async def panel_tickets(interaction: discord.Interaction, imagen_url: str = None):
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("❌ Solo administradores pueden usar esto.", ephemeral=True)
        return

    embed = discord.Embed(
        title="🎫 FLAWLESS — SOPORTE & PEDIDOS",
        description=(
            "Selecciona el botón correspondiente según lo que necesites:\n\n"
            "🛒 **Hacer Pedido:** Para adquirir productos o consultar disponibilidad.\n"
            "🛠️ **Soporte General:** Para dudas, ayuda con tu compra o reportes."
        ),
        color=discord.Color.purple()
    )
    if imagen_url:
        embed.set_image(url=imagen_url)
    embed.set_footer(text="Flawless' • Atención rápida y segura")

    await interaction.channel.send(embed=embed, view=PanelTicketsView())
    await interaction.response.send_message("✅ Panel de tickets publicado.", ephemeral=True)

# --- COMANDO DE RESEÑAS / VOUCHES ---
@bot.tree.command(name="vouch", description="Deja una reseña sobre tu compra en Flawless")
@app_commands.describe(
    estrellas="Calificación del 1 al 5",
    comentario="¿Qué compraste y cómo fue tu experiencia?"
)
@app_commands.choices(estrellas=[
    app_commands.Choice(name="⭐⭐⭐⭐⭐ (5/5)", value=5),
    app_commands.Choice(name="⭐⭐⭐⭐ (4/5)", value=4),
    app_commands.Choice(name="⭐⭐⭐ (3/5)", value=3),
    app_commands.Choice(name="⭐⭐ (2/5)", value=2),
    app_commands.Choice(name="⭐ (1/5)", value=1),
])
async def vouch(interaction: discord.Interaction, estrellas: app_commands.Choice[int], comentario: str):
    canal_resenas = bot.get_channel(ID_CANAL_RESENAS)
    if not canal_resenas:
        await interaction.response.send_message("⚠️ El canal de reseñas no está configurado aún.", ephemeral=True)
        return

    texto_estrellas = "⭐" * estrellas.value
    embed = discord.Embed(
        title="✨ Nueva Reseña Verificada — Flawless'",
        description=f"**Calificación:** {texto_estrellas}\n**Comentario:** {comentario}",
        color=discord.Color.gold()
    )
    embed.set_author(name=interaction.user.display_name, icon_url=interaction.user.display_avatar.url)
    embed.set_footer(text=f"ID Cliente: {interaction.user.id}")

    await canal_resenas.send(embed=embed)
    await interaction.response.send_message(f"💜 ¡Gracias por tu reseña! Se publicó en {canal_resenas.mention}.", ephemeral=True)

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
