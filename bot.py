import os
import io
import random
import threading
import asyncio
from datetime import datetime, timedelta
import discord
from discord import app_commands
from discord.ext import commands
from flask import Flask

# ==============================================================================
# 1. CONFIGURACIÓN DE IDs (Reemplaza con los tuyos sin comillas)
# ==============================================================================
ID_CANAL_BIENVENIDA = 1579961283195838575   # ID del canal de bienvenidas
ID_AUTOROL = 1579957734101753856            # ID del rol MIEMBRO
ID_ROL_STAFF = 1579957444132610159          # ID del rol STAFF
ID_ROL_CLIENTE = 1579957645757124761        # ID del rol CLIENTE VIP (se da al entregar)
ID_CATEGORIA_TICKETS = 1579960706680234164  # ID de la categoría SOPORTE Y PEDIDOS
ID_CANAL_RESENAS = 1579962265765941438      # ID del canal de reseñas (/vouch)
ID_CANAL_ENTREGAS = 1579962265765941438     # ID del canal donde se anuncian entregas
ID_CANAL_LOGS = 1579962556913557504         # ID del canal privado de logs y transcripciones
ID_CANAL_CONTADOR = 1581901214990204978       # ID del canal de voz para contador (0 si no usas)

# ==============================================================================
# 2. CATÁLOGO DE PRODUCTOS Y CUPONES (Personalízalos a tu gusto)
# ==============================================================================
CATALOGO = {
    "sensi_ios": {
        "nombre": "📱 Sensi iPhone (iOS)",
        "precio": "8 USD",
        "stock": "✅ Disponible",
        "descripcion": (
            "**Sensibilidad:**\n"
            "• Free Fire 0 delay\n"
            "• Ajustes de mira y precisión\n"
            "• Método 2x y full rojo\n"
            "• Sensi 1, 2 y 3 incluidas\n\n"
            "**Optimización:**\n"
            "• Optimización de rendimiento en iOS\n"
            "• Mejor respuesta táctil durante las partidas\n"
            "• Ajustes para evitar caídas de FPS\n"
            "• Mayor fluidez y estabilidad"
        )
    },
    "sensi_android": {
        "nombre": "🤖 Sensi Android",
        "precio": "8 USD",
        "stock": "✅ Disponible",
        "descripcion": (
            "**Sensibilidad:**\n"
            "• Configuración DPI + Velocidad de puntero\n"
            "• Ajustes personalizados por marca de teléfono\n"
            "• Método 2x y full rojo\n"
            "• Guía paso a paso de instalación"
        )
    },
    "optimizacion": {
        "nombre": "⚡ Optimización iOS y Android",
        "precio": "5 USD",
        "stock": "✅ Disponible",
        "descripcion": (
            "**Optimización:**\n"
            "• Optimización completa de rendimiento en iOS y Android\n"
            "• Reducción de lag y mejor respuesta táctil\n"
            "• Ajustes para evitar caídas de FPS\n"
            "• Mayor fluidez y estabilidad en partidas"
        )
    }
}

# Cupones activos: "CODIGO": "Descripción del descuento"
CUPONES_ACTIVOS = {
    "FLAWLESS10": "10% de descuento en cualquier producto",
    "VIP20": "20% de descuento en compras mayores a 8 USD"
}

RESPUESTAS_AUTO = {
    "precio": "💸 Usa el comando `/catalogo` para ver todos nuestros productos y precios, o abre un ticket en soporte.",
    "precios": "💸 Usa el comando `/catalogo` para ver todos nuestros productos y precios, o abre un ticket en soporte.",
    "pago": "💳 Aceptamos PayPal,Zelle,Cash App y Binance. Abre un ticket para coordinar tu compra.",
    "pagos": "💳 Aceptamos PayPal,Zelle,Cash App y Binance. Abre un ticket para coordinar tu compra.",
    "comprar": "🛒 Para realizar un pedido, usa `/catalogo` o abre un ticket en nuestro canal de soporte.",
    "pedido": "🛒 Para realizar un pedido, usa `/catalogo` o abre un ticket en nuestro canal de soporte.",
    "soporte": "🛠️ ¿Necesitas asistencia? Abre un ticket en el canal de soporte y nuestro equipo te atenderá."
}

# Variables internas en memoria
total_entregas = 0
participantes_sorteo = {}  # {message_id: set(user_ids)}

# ==============================================================================
# 3. SERVIDOR WEB 24/7
# ==============================================================================
app = Flask('')

@app.route('/')
def home():
    return "Bot Flawless Fase 4 activo 24/7"

def run_web():
    port = int(os.environ.get("PORT", 8000))
    app.run(host='0.0.0.0', port=port)

# ==============================================================================
# 4. VISTAS Y BOTONES PERSISTENTES (TICKETS + CATÁLOGO + SORTEOS)
# ==============================================================================
async def enviar_log(guild: discord.Guild, titulo: str, descripcion: str, color=discord.Color.blurple(), archivo=None):
    canal_logs = guild.get_channel(ID_CANAL_LOGS)
    if canal_logs:
        embed = discord.Embed(title=titulo, description=descripcion, color=color, timestamp=datetime.utcnow())
        await canal_logs.send(embed=embed, file=archivo)

async def crear_canal_ticket(interaction: discord.Interaction, tipo: str, detalle_extra: str = ""):
    guild = interaction.guild
    usuario = interaction.user
    nombre_canal = f"{tipo}-{usuario.name}".lower().replace(" ", "-")[:25]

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
    desc = (
        f"Hola {usuario.mention}, bienvenido a tu canal privado de atención.\n\n"
        "• Describe detalladamente lo que necesitas.\n"
        "• Si tienes un código de descuento, usa `/canjear` aquí mismo.\n"
        "• Un miembro de nuestro equipo te atenderá en breve."
    )
    if detalle_extra:
        desc += f"\n\n**Producto seleccionado:** {detalle_extra}"

    embed = discord.Embed(title=titulo, description=desc, color=discord.Color.purple())
    mencion_staff = rol_staff.mention if rol_staff else ""
    await canal_ticket.send(content=f"{usuario.mention} {mencion_staff}", embed=embed, view=ControlesTicketView())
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

class ControlesTicketView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Reclamar Ticket", style=discord.ButtonStyle.primary, emoji="🙋‍♂️", custom_id="reclamar_ticket")
    async def boton_reclamar(self, interaction: discord.Interaction, button: discord.ui.Button):
        rol_staff = interaction.guild.get_role(ID_ROL_STAFF)
        es_staff = interaction.user.guild_permissions.manage_messages or (rol_staff and rol_staff in interaction.user.roles)
        if not es_staff:
            await interaction.response.send_message("❌ Solo el equipo de Staff puede reclamar tickets.", ephemeral=True)
            return

        button.disabled = True
        button.label = f"Atendido por {interaction.user.display_name}"
        await interaction.message.edit(view=self)
        embed = discord.Embed(
            description=f"🙋‍♂️ Este ticket ahora está siendo atendido por **{interaction.user.mention}**.",
            color=discord.Color.green()
        )
        await interaction.response.send_message(embed=embed)

    @discord.ui.button(label="Cerrar Ticket", style=discord.ButtonStyle.danger, emoji="🔒", custom_id="cerrar_ticket")
    async def boton_cerrar(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message("🔒 Guardando historial y cerrando ticket en 5 segundos...")

        # Generar transcripción .txt antes de borrar
        lineas = [f"=== TRANSCRIPCIÓN DE TICKET: #{interaction.channel.name} ===",
                  f"Cerrado por: {interaction.user} ({interaction.user.id})\n"]
        async for msg in interaction.channel.history(limit=200, oldest_first=True):
            hora = msg.created_at.strftime("%Y-%m-%d %H:%M")
            lineas.append(f"[{hora}] {msg.author}: {msg.content}")

        contenido_txt = "\n".join(lineas).encode("utf-8")
        archivo_log = discord.File(io.BytesIO(contenido_txt), filename=f"transcripcion-{interaction.channel.name}.txt")

        await enviar_log(
            interaction.guild,
            "📁 Ticket Cerrado",
            f"**Canal:** `#{interaction.channel.name}`\n**Cerrado por:** {interaction.user.mention}",
            color=discord.Color.orange(),
            archivo=archivo_log
        )

        await asyncio.sleep(5)
        await interaction.channel.delete()

# --- MENÚ DESPLEGABLE DE CATÁLOGO ---
class CatalogoSelect(discord.ui.Select):
    def __init__(self):
        opciones = [
            discord.SelectOption(
                label=datos["nombre"],
                description=f"Precio: {datos['precio']} | {datos['stock']}",
                value=clave
            )
            for clave, datos in CATALOGO.items()
        ]
        super().__init__(
            placeholder="🛍️ Elige un producto para ver detalles...",
            min_values=1,
            max_values=1,
            options=opciones,
            custom_id="select_catalogo_flawless"
        )

    async def callback(self, interaction: discord.Interaction):
        clave = self.values[0]
        prod = CATALOGO[clave]
        embed = discord.Embed(
            title=f"{prod['nombre']} — Flawless'",
            description=f"{prod['descripcion']}\n\n💵 **Precio:** `{prod['precio']}`\n📦 **Estado:** {prod['stock']}",
            color=discord.Color.purple()
        )
        await interaction.response.send_message(embed=embed, view=ComprarProductoView(prod["nombre"], prod["precio"]), ephemeral=True)

class CatalogoView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(CatalogoSelect())

class ComprarProductoView(discord.ui.View):
    def __init__(self, nombre_prod: str, precio_prod: str):
        super().__init__(timeout=180)
        self.nombre_prod = nombre_prod
        self.precio_prod = precio_prod

    @discord.ui.button(label="Comprar este producto", style=discord.ButtonStyle.success, emoji="🛒")
    async def comprar_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await crear_canal_ticket(interaction, "pedido", f"{self.nombre_prod} ({self.precio_prod})")

# --- BOTÓN DE SORTEOS ---
class SorteoView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Participar", style=discord.ButtonStyle.success, emoji="🎉", custom_id="participar_sorteo")
    async def participar(self, interaction: discord.Interaction, button: discord.ui.Button):
        msg_id = interaction.message.id
        if msg_id not in participantes_sorteo:
            participantes_sorteo[msg_id] = set()

        if interaction.user.id in participantes_sorteo[msg_id]:
            participantes_sorteo[msg_id].remove(interaction.user.id)
            await interaction.response.send_message("❌ Saliste del sorteo.", ephemeral=True)
        else:
            participantes_sorteo[msg_id].add(interaction.user.id)
            await interaction.response.send_message("✅ ¡Ya estás participando en el sorteo!", ephemeral=True)

        button.label = f"Participar ({len(participantes_sorteo[msg_id])})"
        await interaction.message.edit(view=self)

# ==============================================================================
# 5. CONFIGURACIÓN PRINCIPAL DEL BOT
# ==============================================================================
intents = discord.Intents.all()

class MiBot(commands.Bot):
    def __init__(self):
        super().__init__(command_prefix="!", intents=intents)

    async def setup_hook(self):
        self.add_view(PanelTicketsView())
        self.add_view(ControlesTicketView())
        self.add_view(CatalogoView())
        self.add_view(SorteoView())
        await self.tree.sync()
        print(f"Comandos y vistas Fase 4 sincronizados para {self.user}")

bot = MiBot()

@bot.event
async def on_ready():
    print(f"✅ Conectado como {bot.user}")
    await bot.change_presence(activity=discord.Game(name="Flawless' Store | /catalogo"))

# ==============================================================================
# 6. EVENTOS AUTOMÁTICOS (BIENVENIDA, AUTOROL Y LOGS)
# ==============================================================================
@bot.event
async def on_member_join(member):
    if ID_AUTOROL != 0:
        rol = member.guild.get_role(ID_AUTOROL)
        if rol:
            try:
                await member.add_roles(rol)
            except discord.Forbidden:
                print("⚠️ Sube el rol del bot por encima de MIEMBRO.")

    canal = bot.get_channel(ID_CANAL_BIENVENIDA)
    if canal:
        embed = discord.Embed(
            title="👋 ¡Nuevo miembro en Flawless!",
            description=f"Bienvenido/a {member.mention} a **{member.guild.name}**.\nContigo ya somos **{member.guild.member_count}** miembros.",
            color=discord.Color.purple()
        )
        embed.set_thumbnail(url=member.display_avatar.url)
        await canal.send(embed=embed)

@bot.event
async def on_message_delete(message):
    if message.author.bot or not message.guild:
        return
    await enviar_log(
        message.guild,
        "🗑️ Mensaje Eliminado",
        f"**Autor:** {message.author.mention}\n**Canal:** {message.channel.mention}\n**Contenido:** {message.content or '*[Archivo/Imagen]*'}",
        color=discord.Color.red()
    )

@bot.event
async def on_message_edit(before, after):
    if before.author.bot or not before.guild or before.content == after.content:
        return
    await enviar_log(
        before.guild,
        "✏️ Mensaje Editado",
        f"**Autor:** {before.author.mention}\n**Canal:** {before.channel.mention}\n**Antes:** {before.content}\n**Después:** {after.content}",
        color=discord.Color.gold()
    )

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

# ==============================================================================
# 7. COMANDOS DE TIENDA (CATÁLOGO, ENTREGA, CUPONES, CONTADOR)
# ==============================================================================
@bot.tree.command(name="catalogo", description="Muestra el catálogo interactivo de productos de Flawless")
async def catalogo_cmd(interaction: discord.Interaction):
    embed = discord.Embed(
        title="🛍️ CATÁLOGO OFICIAL — FLAWLESS'",
        description=(
            "Selecciona un producto en el menú desplegable de abajo para ver sus características, "
            "precio y abrir tu ticket de compra al instante."
        ),
        color=discord.Color.purple()
    )
    embed.set_footer(text="Flawless' • Calidad y entrega rápida")
    await interaction.channel.send(embed=embed, view=CatalogoView())
    await interaction.response.send_message("✅ Catálogo publicado.", ephemeral=True)

@bot.tree.command(name="entregar", description="Registra una entrega, da rol Cliente VIP y suma al contador")
@app_commands.describe(cliente="Usuario que compró", producto="Producto entregado")
async def entregar(interaction: discord.Interaction, cliente: discord.Member, producto: str):
    global total_entregas
    if not interaction.user.guild_permissions.manage_messages:
        await interaction.response.send_message("❌ Solo el Staff puede registrar entregas.", ephemeral=True)
        return

    # Dar rol Cliente VIP
    rol_cliente = interaction.guild.get_role(ID_ROL_CLIENTE)
    if rol_cliente:
        try:
            await cliente.add_roles(rol_cliente)
        except discord.Forbidden:
            pass

    # Sumar al contador
    total_entregas += 1
    if ID_CANAL_CONTADOR != 0:
        canal_voz = interaction.guild.get_channel(ID_CANAL_CONTADOR)
        if canal_voz:
            try:
                await canal_voz.edit(name=f"🛒 Entregas: {total_entregas}")
            except Exception:
                pass

    # Publicar en canal de entregas
    canal_entregas = interaction.guild.get_channel(ID_CANAL_ENTREGAS)
    canal_resenas = interaction.guild.get_channel(ID_CANAL_RESENAS)
    mencion_resenas = canal_resenas.mention if canal_resenas else "#reseñas"

    if canal_entregas:
        embed_pub = discord.Embed(
            title="📦 ¡Nueva Entrega Completada — Flawless'!",
            description=(
                f"**Cliente:** {cliente.mention}\n"
                f"**Producto:** {producto}\n"
                f"**Entregado por:** {interaction.user.mention}\n"
                f"**Entrega N.º:** `#{total_entregas}`"
            ),
            color=discord.Color.green()
        )
        embed_pub.set_thumbnail(url=cliente.display_avatar.url)
        await canal_entregas.send(embed=embed_pub)

    embed_ticket = discord.Embed(
        title="✅ ¡Pedido Entregado con Éxito!",
        description=(
            f"Gracias por confiar en **Flawless'**, {cliente.mention}.\n"
            f"Ya recibiste tu rol **Cliente VIP**.\n\n"
            f"⭐ Nos ayudarías muchísimo dejando tu reseña con `/vouch` en {mencion_resenas}."
        ),
        color=discord.Color.purple()
    )
    await interaction.response.send_message(content=cliente.mention, embed=embed_ticket)

@bot.tree.command(name="ajustar_contador", description="Fija el número inicial del contador de entregas")
@app_commands.describe(numero="Número total de entregas actuales")
async def ajustar_contador(interaction: discord.Interaction, numero: int):
    global total_entregas
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("❌ Solo administradores.", ephemeral=True)
        return
    total_entregas = numero
    if ID_CANAL_CONTADOR != 0:
        canal_voz = interaction.guild.get_channel(ID_CANAL_CONTADOR)
        if canal_voz:
            await canal_voz.edit(name=f"🛒 Entregas: {total_entregas}")
    await interaction.response.send_message(f"✅ Contador actualizado a **{total_entregas}** entregas.", ephemeral=True)

@bot.tree.command(name="canjear", description="Valida un código de descuento dentro de tu ticket")
@app_commands.describe(codigo="Escribe tu código promocional")
async def canjear(interaction: discord.Interaction, codigo: str):
    clave = codigo.strip().upper()
    if clave in CUPONES_ACTIVOS:
        embed = discord.Embed(
            title="🎟️ ¡Cupón Válido Aplicado!",
            description=f"**Código:** `{clave}`\n**Beneficio:** {CUPONES_ACTIVOS[clave]}\n\n*El Staff aplicará esta rebaja a tu pedido.*",
            color=discord.Color.green()
        )
        await interaction.response.send_message(embed=embed)
    else:
        await interaction.response.send_message("❌ Ese código de descuento no existe o ya expiró.", ephemeral=True)

# ==============================================================================
# 8. SORTEOS PROPIOS (/sorteo)
# ==============================================================================
@bot.tree.command(name="sorteo", description="Inicia un sorteo con botón de participación")
@app_commands.describe(minutos="Duración en minutos", premio="¿Qué se va a sortear?")
async def sorteo(interaction: discord.Interaction, minutos: int, premio: str):
    if not interaction.user.guild_permissions.manage_guild:
        await interaction.response.send_message("❌ No tienes permiso para crear sorteos.", ephemeral=True)
        return

    fin = datetime.utcnow() + timedelta(minutes=minutos)
    timestamp_discord = int(fin.timestamp())

    embed = discord.Embed(
        title="🎁 ¡NUEVO SORTEO EN FLAWLESS'!",
        description=(
            f"**Premio:** {premio}\n"
            f"**Organizado por:** {interaction.user.mention}\n"
            f"**Finaliza:** <t:{timestamp_discord}:R>\n\n"
            "Toca el botón **🎉 Participar** de abajo para entrar."
        ),
        color=discord.Color.gold()
    )
    await interaction.response.send_message("✅ Sorteo lanzado.", ephemeral=True)
    msg = await interaction.channel.send(embed=embed, view=SorteoView())
    participantes_sorteo[msg.id] = set()

    await asyncio.sleep(minutos * 60)

    lista = list(participantes_sorteo.get(msg.id, []))
    if lista:
        ganador_id = random.choice(lista)
        ganador = interaction.guild.get_member(ganador_id)
        mencion_ganador = ganador.mention if ganador else f"<@{ganador_id}>"
        embed_fin = discord.Embed(
            title="🎊 ¡SORTEO FINALIZADO!",
            description=f"**Premio:** {premio}\n**Ganador:** {mencion_ganador}\n\nAbre un ticket para reclamar tu premio.",
            color=discord.Color.green()
        )
        await msg.edit(embed=embed_fin, view=None)
        await interaction.channel.send(f"🎉 ¡Felicidades {mencion_ganador}! Ganaste **{premio}**.")
    else:
        await msg.edit(content="⚠️ Sorteo finalizado sin participantes.", view=None)

# ==============================================================================
# 9. TICKETS, RESEÑAS, BLOQUEO DE CANAL Y MODERACIÓN
# ==============================================================================
@bot.tree.command(name="panel_tickets", description="Publica el mensaje con botones para abrir tickets")
@app_commands.describe(imagen_url="Enlace opcional de tu banner de Flawless")
async def panel_tickets(interaction: discord.Interaction, imagen_url: str = None):
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("❌ Solo administradores.", ephemeral=True)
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

@bot.tree.command(name="vouch", description="Deja una reseña sobre tu compra en Flawless")
@app_commands.describe(estrellas="Calificación del 1 al 5", comentario="¿Qué compraste y cómo fue tu experiencia?")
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
    embed = discord.Embed(
        title="✨ Nueva Reseña Verificada — Flawless'",
        description=f"**Calificación:** {'⭐' * estrellas.value}\n**Comentario:** {comentario}",
        color=discord.Color.gold()
    )
    embed.set_author(name=interaction.user.display_name, icon_url=interaction.user.display_avatar.url)
    embed.set_footer(text=f"ID Cliente: {interaction.user.id}")
    await canal_resenas.send(embed=embed)
    await interaction.response.send_message(f"💜 ¡Gracias por tu reseña! Se publicó en {canal_resenas.mention}.", ephemeral=True)

@bot.tree.command(name="lock", description="Bloquea el chat del canal actual para los miembros")
async def lock(interaction: discord.Interaction):
    if not interaction.user.guild_permissions.manage_channels:
        await interaction.response.send_message("❌ No tienes permiso para bloquear canales.", ephemeral=True)
        return
    await interaction.channel.set_permissions(interaction.guild.default_role, send_messages=False)
    await interaction.response.send_message("🔒 **Canal bloqueado.** Solo el Staff puede escribir aquí ahora.")

@bot.tree.command(name="unlock", description="Desbloquea el chat del canal actual")
async def unlock(interaction: discord.Interaction):
    if not interaction.user.guild_permissions.manage_channels:
        await interaction.response.send_message("❌ No tienes permiso para desbloquear canales.", ephemeral=True)
        return
    await interaction.channel.set_permissions(interaction.guild.default_role, send_messages=True)
    await interaction.response.send_message("🔓 **Canal desbloqueado.** Los miembros ya pueden escribir de nuevo.")

@bot.tree.command(name="clear", description="Borra una cantidad de mensajes del canal")
@app_commands.describe(cantidad="Número de mensajes a borrar (1 a 100)")
async def clear(interaction: discord.Interaction, cantidad: int):
    if not interaction.user.guild_permissions.manage_messages:
        await interaction.response.send_message("❌ No tienes permiso.", ephemeral=True)
        return
    if cantidad < 1 or cantidad > 100:
        await interaction.response.send_message("⚠️ Indica un número entre 1 y 100.", ephemeral=True)
        return
    await interaction.response.defer(ephemeral=True)
    borrados = await interaction.channel.purge(limit=cantidad)
    await interaction.followup.send(f"🧹 Se borraron **{len(borrados)}** mensajes.", ephemeral=True)

@bot.tree.command(name="kick", description="Expulsa a un miembro del servidor")
@app_commands.describe(miembro="Usuario a expulsar", razon="Motivo")
async def kick(interaction: discord.Interaction, miembro: discord.Member, razon: str = "Sin motivo"):
    if not interaction.user.guild_permissions.kick_members:
        await interaction.response.send_message("❌ No tienes permiso.", ephemeral=True)
        return
    await miembro.kick(reason=razon)
    await enviar_log(interaction.guild, "👢 Miembro Expulsado", f"**Usuario:** {miembro}\n**Staff:** {interaction.user.mention}\n**Motivo:** {razon}")
    await interaction.response.send_message(f"👢 **{miembro.name}** fue expulsado. Motivo: *{razon}*")

@bot.tree.command(name="ban", description="Banea permanentemente a un miembro")
@app_commands.describe(miembro="Usuario a banear", razon="Motivo")
async def ban(interaction: discord.Interaction, miembro: discord.Member, razon: str = "Sin motivo"):
    if not interaction.user.guild_permissions.ban_members:
        await interaction.response.send_message("❌ No tienes permiso.", ephemeral=True)
        return
    await miembro.ban(reason=razon)
    await enviar_log(interaction.guild, "🔨 Miembro Baneado", f"**Usuario:** {miembro}\n**Staff:** {interaction.user.mention}\n**Motivo:** {razon}")
    await interaction.response.send_message(f"🔨 **{miembro.name}** fue baneado. Motivo: *{razon}*")

@bot.tree.command(name="timeout", description="Aísla temporalmente a un miembro")
@app_commands.describe(miembro="Usuario a silenciar", minutos="Duración en minutos", razon="Motivo")
async def timeout(interaction: discord.Interaction, miembro: discord.Member, minutos: int, razon: str = "Sin motivo"):
    if not interaction.user.guild_permissions.moderate_members:
        await interaction.response.send_message("❌ No tienes permiso.", ephemeral=True)
        return
    await miembro.timeout(timedelta(minutes=minutos), reason=razon)
    await interaction.response.send_message(f"⏳ **{miembro.name}** fue aislado por **{minutos} minutos**. Motivo: *{razon}*")

@bot.tree.command(name="ping", description="Revisa la velocidad del bot")
async def ping(interaction: discord.Interaction):
    await interaction.response.send_message(f"🏓 ¡Pong! Latencia: **{round(bot.latency * 1000)}ms**", ephemeral=True)

@bot.tree.command(name="embed", description="Envía un anuncio bonito como el bot")
@app_commands.describe(titulo="Título del aviso", mensaje="Contenido del aviso")
async def embed_cmd(interaction: discord.Interaction, titulo: str, mensaje: str):
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("❌ Solo administradores.", ephemeral=True)
        return
    embed = discord.Embed(title=titulo, description=mensaje, color=discord.Color.purple())
    await interaction.channel.send(embed=embed)
    await interaction.response.send_message("✅ Anuncio enviado.", ephemeral=True)

# ==============================================================================
# 10. ENCENDIDO
# ==============================================================================
if __name__ == "__main__":
    threading.Thread(target=run_web).start()
    TOKEN = os.environ.get("DISCORD_TOKEN")
    bot.run(TOKEN)
