"""Generador del ejecutable portable y del instalador todo-en-uno para Windows.

Uso:
    .venv\\Scripts\\python.exe empaquetar_aplicacion.py

Salidas en dist/:
    1. dist/VidrieriaCentral_Portable/       -> Carpeta portable lista para copiar y usar
    2. dist/Instalador_VidrieriaCentral.exe  -> Instalador único todo-en-uno para Windows
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

from PIL import Image, ImageDraw

RAIZ = Path(__file__).resolve().parent
CARPETA_DIST = RAIZ / "dist"
CARPETA_BUILD = RAIZ / "build"
CARPETA_PORTABLE = CARPETA_DIST / "VidrieriaCentral_Portable"
RUTA_ICONO = RAIZ / "static" / "assets" / "icono_vidrieria_central.ico"
RUTA_LANZADOR_RAIZ = RAIZ / "VidrieriaCentral.exe"
RUTA_INSTALADOR = CARPETA_DIST / "Instalador_VidrieriaCentral.exe"
RUTA_CSC = Path(r"C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe")


CODIGO_CS_LANZADOR = r"""
using System;
using System.Diagnostics;
using System.IO;
using System.Text;
using System.Windows.Forms;

namespace VidrieriaCentralLauncher
{
    static class Program
    {
        private static string EscaparArgumento(string arg)
        {
            if (string.IsNullOrEmpty(arg)) return "\"\"";
            if (arg.IndexOfAny(new char[] { ' ', '\t', '"' }) < 0) return arg;
            StringBuilder sb = new StringBuilder();
            sb.Append('"');
            foreach (char c in arg)
            {
                if (c == '"') sb.Append("\\\"");
                else sb.Append(c);
            }
            sb.Append('"');
            return sb.ToString();
        }

        private static string UnirArgumentos(string[] args)
        {
            if (args == null || args.Length == 0) return "";
            string[] escapados = new string[args.Length];
            for (int i = 0; i < args.Length; i++)
                escapados[i] = EscaparArgumento(args[i]);
            return string.Join(" ", escapados);
        }

        [STAThread]
        static int Main(string[] args)
        {
            string raiz = AppDomain.CurrentDomain.BaseDirectory;
            string scriptEscritorio = Path.Combine(raiz, "escritorio.py");
            string pythonw = Path.Combine(raiz, ".venv", "Scripts", "pythonw.exe");
            string python = Path.Combine(raiz, ".venv", "Scripts", "python.exe");
            string portableExe = Path.Combine(raiz, "dist", "VidrieriaCentral_Portable", "VidrieriaCentral.exe");
            string extraArgs = UnirArgumentos(args);

            try
            {
                ProcessStartInfo psi = null;
                if (File.Exists(scriptEscritorio) && File.Exists(pythonw))
                {
                    psi = new ProcessStartInfo(pythonw, string.Format("\"{0}\" {1}", scriptEscritorio, extraArgs).Trim());
                    psi.WorkingDirectory = raiz;
                    psi.UseShellExecute = false;
                }
                else if (File.Exists(scriptEscritorio) && File.Exists(python))
                {
                    psi = new ProcessStartInfo(python, string.Format("\"{0}\" {1}", scriptEscritorio, extraArgs).Trim());
                    psi.WorkingDirectory = raiz;
                    psi.UseShellExecute = false;
                    psi.CreateNoWindow = true;
                }
                else if (File.Exists(portableExe))
                {
                    psi = new ProcessStartInfo(portableExe, extraArgs);
                    psi.WorkingDirectory = Path.GetDirectoryName(portableExe);
                    psi.UseShellExecute = false;
                }
                else
                {
                    MessageBox.Show(
                        "No se encontró el entorno virtual (.venv) ni el ejecutable portable en:\n" + raiz,
                        "Vidriería Central",
                        MessageBoxButtons.OK,
                        MessageBoxIcon.Error
                    );
                    return 1;
                }

                Process.Start(psi);
                return 0;
            }
            catch (Exception ex)
            {
                MessageBox.Show(
                    "No se pudo iniciar Vidriería Central:\n" + ex.Message,
                    "Vidriería Central",
                    MessageBoxButtons.OK,
                    MessageBoxIcon.Error
                );
                return 1;
            }
        }
    }
}
"""


CODIGO_CS_DESINSTALADOR = r"""
using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Windows.Forms;
using Microsoft.Win32;

namespace VidrieriaCentralUninstaller
{
    static class Program
    {
        [STAThread]
        static int Main(string[] args)
        {
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            bool silencioso = Array.IndexOf(args, "--silencioso") >= 0;

            if (!silencioso)
            {
                DialogResult resp = MessageBox.Show(
                    "¿Deseas desinstalar Vidriería Central de este equipo?\n\n" +
                    "Tus PDFs guardados en Documentos\\Vidriería Central\\Presupuestos NO se borrarán.",
                    "Desinstalar Vidriería Central",
                    MessageBoxButtons.YesNo,
                    MessageBoxIcon.Question
                );
                if (resp != DialogResult.Yes) return 0;
            }

            try
            {
                foreach (Process proc in Process.GetProcessesByName("VidrieriaCentral"))
                {
                    try { proc.Kill(); proc.WaitForExit(3000); } catch { }
                }

                string escritorio = Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory);
                string menuInicio = Environment.GetFolderPath(Environment.SpecialFolder.Programs);
                string lnkEscritorio = Path.Combine(escritorio, "Vidriería Central.lnk");
                string lnkMenu = Path.Combine(menuInicio, "Vidriería Central.lnk");
                if (File.Exists(lnkEscritorio)) File.Delete(lnkEscritorio);
                if (File.Exists(lnkMenu)) File.Delete(lnkMenu);

                Registry.CurrentUser.DeleteSubKeyTree(
                    @"Software\Microsoft\Windows\CurrentVersion\Uninstall\VidrieriaCentral",
                    false
                );

                string exeActual = Assembly.GetExecutingAssembly().Location;
                string carpetaApp = Path.GetDirectoryName(exeActual);
                if (!string.IsNullOrEmpty(carpetaApp) && Directory.Exists(carpetaApp))
                {
                    ProcessStartInfo psi = new ProcessStartInfo("cmd.exe",
                        string.Format("/C timeout /t 2 /nobreak >nul & rmdir /s /q \"{0}\"", carpetaApp));
                    psi.CreateNoWindow = true;
                    psi.UseShellExecute = false;
                    Process.Start(psi);
                }

                if (!silencioso)
                {
                    MessageBox.Show(
                        "Vidriería Central se desinstaló correctamente. Tus presupuestos en PDF siguen intactos.",
                        "Vidriería Central",
                        MessageBoxButtons.OK,
                        MessageBoxIcon.Information
                    );
                }
                return 0;
            }
            catch (Exception ex)
            {
                if (!silencioso)
                {
                    MessageBox.Show("Error al desinstalar: " + ex.Message, "Vidriería Central",
                        MessageBoxButtons.OK, MessageBoxIcon.Error);
                }
                return 1;
            }
        }
    }
}
"""


CODIGO_CS_INSTALADOR = r"""
using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Net;
using System.Reflection;
using System.Threading;
using System.Windows.Forms;
using Microsoft.Win32;

namespace VidrieriaCentralInstaller
{
    public class VentanaInstalador : Form
    {
        private CheckBox chkEscritorio;
        private CheckBox chkMenuInicio;
        private CheckBox chkAbrirAlTerminar;
        private ProgressBar barraProgreso;
        private Label lblEstado;
        private Button btnInstalar;
        private Button btnCancelar;
        private string carpetaDestino;

        public VentanaInstalador(string destinoInicial)
        {
            this.carpetaDestino = destinoInicial;
            this.Text = "Instalador — Vidriería Central";
            this.ClientSize = new Size(500, 345);
            this.FormBorderStyle = FormBorderStyle.FixedDialog;
            this.MaximizeBox = false;
            this.StartPosition = FormStartPosition.CenterScreen;
            this.BackColor = Color.FromArgb(243, 242, 241);
            this.Font = new Font("Segoe UI", 9.5f, FontStyle.Regular);

            try
            {
                this.Icon = Icon.ExtractAssociatedIcon(Assembly.GetExecutingAssembly().Location);
            }
            catch { }

            Panel encabezado = new Panel();
            encabezado.BackColor = Color.White;
            encabezado.Location = new Point(0, 0);
            encabezado.Size = new Size(500, 82);
            this.Controls.Add(encabezado);

            Label lblTitulo = new Label();
            lblTitulo.Text = "Vidriería Central — Presupuestos";
            lblTitulo.Font = new Font("Segoe UI", 14f, FontStyle.Bold);
            lblTitulo.ForeColor = Color.FromArgb(32, 31, 30);
            lblTitulo.Location = new Point(24, 16);
            lblTitulo.AutoSize = true;
            encabezado.Controls.Add(lblTitulo);

            Label lblSub = new Label();
            lblSub.Text = "Instalación completa en un paso (no requiere permisos de administrador)";
            lblSub.Font = new Font("Segoe UI", 9f, FontStyle.Regular);
            lblSub.ForeColor = Color.FromArgb(96, 94, 92);
            lblSub.Location = new Point(25, 47);
            lblSub.AutoSize = true;
            encabezado.Controls.Add(lblSub);

            Panel tarjeta = new Panel();
            tarjeta.BackColor = Color.White;
            tarjeta.Location = new Point(24, 98);
            tarjeta.Size = new Size(452, 138);
            this.Controls.Add(tarjeta);

            Label lblInfo = new Label();
            lblInfo.Text = "Tus presupuestos en PDF se guardarán ordenados por mes en:\nDocumentos\\Vidriería Central\\Presupuestos";
            lblInfo.Font = new Font("Segoe UI", 9f, FontStyle.Regular);
            lblInfo.ForeColor = Color.FromArgb(96, 94, 92);
            lblInfo.Location = new Point(16, 12);
            lblInfo.Size = new Size(420, 36);
            tarjeta.Controls.Add(lblInfo);

            chkEscritorio = new CheckBox();
            chkEscritorio.Text = "Crear acceso directo en el Escritorio";
            chkEscritorio.Checked = true;
            chkEscritorio.Location = new Point(18, 54);
            chkEscritorio.AutoSize = true;
            tarjeta.Controls.Add(chkEscritorio);

            chkMenuInicio = new CheckBox();
            chkMenuInicio.Text = "Agregar al Menú Inicio de Windows";
            chkMenuInicio.Checked = true;
            chkMenuInicio.Location = new Point(18, 80);
            chkMenuInicio.AutoSize = true;
            tarjeta.Controls.Add(chkMenuInicio);

            chkAbrirAlTerminar = new CheckBox();
            chkAbrirAlTerminar.Text = "Abrir Vidriería Central al terminar la instalación";
            chkAbrirAlTerminar.Checked = true;
            chkAbrirAlTerminar.Location = new Point(18, 106);
            chkAbrirAlTerminar.AutoSize = true;
            tarjeta.Controls.Add(chkAbrirAlTerminar);

            lblEstado = new Label();
            lblEstado.Text = "Listo para instalar.";
            lblEstado.ForeColor = Color.FromArgb(96, 94, 92);
            lblEstado.Location = new Point(24, 248);
            lblEstado.Size = new Size(452, 20);
            this.Controls.Add(lblEstado);

            barraProgreso = new ProgressBar();
            barraProgreso.Location = new Point(24, 271);
            barraProgreso.Size = new Size(452, 14);
            barraProgreso.Minimum = 0;
            barraProgreso.Maximum = 100;
            this.Controls.Add(barraProgreso);

            btnInstalar = new Button();
            btnInstalar.Text = "Instalar ahora";
            btnInstalar.Font = new Font("Segoe UI", 9.5f, FontStyle.Bold);
            btnInstalar.BackColor = Color.FromArgb(0, 120, 212);
            btnInstalar.ForeColor = Color.White;
            btnInstalar.FlatStyle = FlatStyle.Flat;
            btnInstalar.FlatAppearance.BorderSize = 0;
            btnInstalar.Location = new Point(336, 298);
            btnInstalar.Size = new Size(140, 34);
            btnInstalar.Cursor = Cursors.Hand;
            btnInstalar.Click += AlHacerClicInstalar;
            this.Controls.Add(btnInstalar);

            btnCancelar = new Button();
            btnCancelar.Text = "Cancelar";
            btnCancelar.BackColor = Color.White;
            btnCancelar.ForeColor = Color.FromArgb(32, 31, 30);
            btnCancelar.FlatStyle = FlatStyle.Flat;
            btnCancelar.FlatAppearance.BorderColor = Color.FromArgb(209, 209, 209);
            btnCancelar.Location = new Point(232, 298);
            btnCancelar.Size = new Size(94, 34);
            btnCancelar.Click += delegate { this.Close(); };
            this.Controls.Add(btnCancelar);

            this.AcceptButton = btnInstalar;
        }

        private void ActualizarProgreso(int porcentaje, string mensaje)
        {
            if (this.InvokeRequired)
            {
                this.BeginInvoke(new Action<int, string>(ActualizarProgreso), porcentaje, mensaje);
                return;
            }
            barraProgreso.Value = Math.Max(0, Math.Min(100, porcentaje));
            lblEstado.Text = mensaje;
        }

        private void AlHacerClicInstalar(object sender, EventArgs e)
        {
            btnInstalar.Enabled = false;
            btnCancelar.Enabled = false;
            chkEscritorio.Enabled = false;
            chkMenuInicio.Enabled = false;
            chkAbrirAlTerminar.Enabled = false;

            bool crearEscritorio = chkEscritorio.Checked;
            bool crearMenu = chkMenuInicio.Checked;
            bool abrirApp = chkAbrirAlTerminar.Checked;

            Thread hilo = new Thread(delegate()
            {
                try
                {
                    MotorInstalacion.EjecutarInstalacion(
                        carpetaDestino,
                        crearEscritorio,
                        crearMenu,
                        true,
                        ActualizarProgreso
                    );

                    this.Invoke(new Action(delegate()
                    {
                        if (abrirApp)
                        {
                            string exe = Path.Combine(carpetaDestino, "VidrieriaCentral.exe");
                            if (File.Exists(exe))
                            {
                                ProcessStartInfo psi = new ProcessStartInfo(exe);
                                psi.WorkingDirectory = carpetaDestino;
                                psi.UseShellExecute = true;
                                Process.Start(psi);
                            }
                        }
                        else
                        {
                            MessageBox.Show(
                                "Vidriería Central quedó instalada y lista para usarse.",
                                "Instalación completada",
                                MessageBoxButtons.OK,
                                MessageBoxIcon.Information
                            );
                        }
                        this.Close();
                    }));
                }
                catch (Exception ex)
                {
                    this.Invoke(new Action(delegate()
                    {
                        MessageBox.Show(
                            "Ocurrió un problema durante la instalación:\n" + ex.Message,
                            "Vidriería Central",
                            MessageBoxButtons.OK,
                            MessageBoxIcon.Error
                        );
                        btnInstalar.Enabled = true;
                        btnCancelar.Enabled = true;
                        chkEscritorio.Enabled = true;
                        chkMenuInicio.Enabled = true;
                        chkAbrirAlTerminar.Enabled = true;
                    }));
                }
            });
            hilo.IsBackground = true;
            hilo.Start();
        }
    }

    public static class MotorInstalacion
    {
        private const string CLAVE_WEBVIEW2 = "{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}";

        public static string DestinoPredeterminado()
        {
            string localAppData = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
            return Path.Combine(localAppData, "Programs", "VidrieriaCentral");
        }

        public static bool TieneWebView2Instalado()
        {
            string[] rutas = new string[]
            {
                @"SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\" + CLAVE_WEBVIEW2,
                @"SOFTWARE\Microsoft\EdgeUpdate\Clients\" + CLAVE_WEBVIEW2
            };

            foreach (string ruta in rutas)
            {
                try
                {
                    using (RegistryKey k = Registry.LocalMachine.OpenSubKey(ruta))
                    {
                        if (k != null)
                        {
                            object pv = k.GetValue("pv");
                            if (pv != null && pv.ToString() != "" && pv.ToString() != "0.0.0.0")
                                return true;
                        }
                    }
                }
                catch { }

                try
                {
                    using (RegistryKey k = Registry.CurrentUser.OpenSubKey(ruta))
                    {
                        if (k != null)
                        {
                            object pv = k.GetValue("pv");
                            if (pv != null && pv.ToString() != "" && pv.ToString() != "0.0.0.0")
                                return true;
                        }
                    }
                }
                catch { }
            }
            return false;
        }

        private static void AsegurarWebView2(Action<int, string> reportar)
        {
            reportar(8, "Verificando motor Chromium (Microsoft Edge WebView2)...");
            if (TieneWebView2Instalado()) return;

            reportar(12, "Descargando componente Chromium WebView2 de Microsoft...");
            ServicePointManager.SecurityProtocol = (SecurityProtocolType)3072; // TLS 1.2
            string tempExe = Path.Combine(Path.GetTempPath(), "MicrosoftEdgeWebView2Setup.exe");
            using (WebClient wc = new WebClient())
            {
                wc.DownloadFile("https://go.microsoft.com/fwlink/p/?LinkId=2124703", tempExe);
            }

            reportar(20, "Instalando motor Chromium WebView2...");
            ProcessStartInfo psi = new ProcessStartInfo(tempExe, "/silent /install");
            psi.UseShellExecute = false;
            Process p = Process.Start(psi);
            if (p != null) p.WaitForExit();
            try { if (File.Exists(tempExe)) File.Delete(tempExe); } catch { }
        }

        private static void CrearAccesoDirecto(string rutaLnk, string rutaObjetivo, string directorioTrabajo)
        {
            Type shellType = Type.GetTypeFromProgID("WScript.Shell");
            if (shellType == null) return;
            object shell = Activator.CreateInstance(shellType);
            object acceso = shellType.InvokeMember(
                "CreateShortcut",
                BindingFlags.InvokeMethod,
                null,
                shell,
                new object[] { rutaLnk }
            );
            Type lnkType = acceso.GetType();
            lnkType.InvokeMember("TargetPath", BindingFlags.SetProperty, null, acceso, new object[] { rutaObjetivo });
            lnkType.InvokeMember("WorkingDirectory", BindingFlags.SetProperty, null, acceso, new object[] { directorioTrabajo });
            lnkType.InvokeMember("Description", BindingFlags.SetProperty, null, acceso, new object[] { "Vidriería Central — Generador de Presupuestos" });
            lnkType.InvokeMember("IconLocation", BindingFlags.SetProperty, null, acceso, new object[] { rutaObjetivo + ",0" });
            lnkType.InvokeMember("Save", BindingFlags.InvokeMethod, null, acceso, null);
        }

        private static void RegistrarDesinstalador(string destino, string rutaExe, string rutaDesinstalador)
        {
            using (RegistryKey k = Registry.CurrentUser.CreateSubKey(
                @"Software\Microsoft\Windows\CurrentVersion\Uninstall\VidrieriaCentral"))
            {
                if (k == null) return;
                k.SetValue("DisplayName", "Vidriería Central — Presupuestos");
                k.SetValue("DisplayVersion", "1.0.0");
                k.SetValue("Publisher", "Vidriería Central");
                k.SetValue("InstallLocation", destino);
                k.SetValue("DisplayIcon", rutaExe);
                k.SetValue("UninstallString", "\"" + rutaDesinstalador + "\"");
                k.SetValue("NoModify", 1, RegistryValueKind.DWord);
                k.SetValue("NoRepair", 1, RegistryValueKind.DWord);
            }
        }

        public static void EjecutarInstalacion(
            string destino,
            bool accesoEscritorio,
            bool accesoMenuInicio,
            bool registrarEnSistema,
            Action<int, string> reportar
        )
        {
            AsegurarWebView2(reportar);

            reportar(25, "Preparando carpeta de destino...");
            foreach (Process proc in Process.GetProcessesByName("VidrieriaCentral"))
            {
                try { proc.Kill(); proc.WaitForExit(3000); } catch { }
            }

            Directory.CreateDirectory(destino);

            Assembly asm = Assembly.GetExecutingAssembly();
            using (Stream recurso = asm.GetManifestResourceStream("VidrieriaCentral.Paquete.zip"))
            {
                if (recurso == null)
                    throw new InvalidOperationException("No se encontró el paquete integrado de la aplicación.");

                using (ZipArchive archivoZip = new ZipArchive(recurso, ZipArchiveMode.Read))
                {
                    int total = Math.Max(1, archivoZip.Entries.Count);
                    int actual = 0;
                    foreach (ZipArchiveEntry entrada in archivoZip.Entries)
                    {
                        actual++;
                        string rutaCompleta = Path.GetFullPath(Path.Combine(destino, entrada.FullName));
                        string raizSegura = Path.GetFullPath(destino);
                        if (!rutaCompleta.StartsWith(raizSegura, StringComparison.OrdinalIgnoreCase))
                            continue;

                        if (string.IsNullOrEmpty(entrada.Name))
                        {
                            Directory.CreateDirectory(rutaCompleta);
                            continue;
                        }

                        string dirPadre = Path.GetDirectoryName(rutaCompleta);
                        if (!string.IsNullOrEmpty(dirPadre))
                            Directory.CreateDirectory(dirPadre);

                        entrada.ExtractToFile(rutaCompleta, true);

                        if (actual % 15 == 0 || actual == total)
                        {
                            int avance = 25 + (int)((actual * 60.0) / total);
                            reportar(avance, string.Format("Instalando archivos ({0} de {1})...", actual, total));
                        }
                    }
                }
            }

            // Marca de modo instalado para guardar PDFs en Documentos\Vidriería Central\Presupuestos
            File.WriteAllText(Path.Combine(destino, ".modo_instalado"), "1");

            string misDocumentos = Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments);
            string carpetaPresupuestos = Path.Combine(misDocumentos, "Vidriería Central", "Presupuestos");
            Directory.CreateDirectory(carpetaPresupuestos);

            string rutaExe = Path.Combine(destino, "VidrieriaCentral.exe");
            string rutaDesinst = Path.Combine(destino, "Desinstalar.exe");

            reportar(90, "Configurando accesos directos...");
            if (accesoEscritorio)
            {
                string escritorio = Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory);
                CrearAccesoDirecto(Path.Combine(escritorio, "Vidriería Central.lnk"), rutaExe, destino);
            }
            if (accesoMenuInicio)
            {
                string menu = Environment.GetFolderPath(Environment.SpecialFolder.Programs);
                CrearAccesoDirecto(Path.Combine(menu, "Vidriería Central.lnk"), rutaExe, destino);
            }
            if (registrarEnSistema && File.Exists(rutaDesinst))
            {
                RegistrarDesinstalador(destino, rutaExe, rutaDesinst);
            }

            reportar(100, "¡Instalación completada!");
        }
    }

    static class Program
    {
        [STAThread]
        static int Main(string[] args)
        {
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);

            bool silencioso = false;
            bool crearAccesos = true;
            bool registrarSistema = true;
            string destino = MotorInstalacion.DestinoPredeterminado();

            for (int i = 0; i < args.Length; i++)
            {
                if (args[i] == "--silencioso") silencioso = true;
                else if (args[i] == "--sin-accesos") crearAccesos = false;
                else if (args[i] == "--sin-registro") registrarSistema = false;
                else if (args[i] == "--destino" && i + 1 < args.Length)
                {
                    destino = Path.GetFullPath(args[++i]);
                }
            }

            if (silencioso)
            {
                try
                {
                    MotorInstalacion.EjecutarInstalacion(
                        destino,
                        crearAccesos,
                        crearAccesos,
                        registrarSistema,
                        delegate(int p, string m) { }
                    );
                    return 0;
                }
                catch (Exception ex)
                {
                    Console.Error.WriteLine("ERROR_INSTALADOR: " + ex.Message);
                    return 1;
                }
            }

            Application.Run(new VentanaInstalador(destino));
            return 0;
        }
    }
}
"""


def generar_icono_oficial() -> Path:
    """Dibuja el isotipo de doble cristal de Vidriería Central en formato .ico."""
    lienzo = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
    dibujo = ImageDraw.Draw(lienzo)

    # Fondo redondeado suave blanco cálido con borde sutil para destacar en barra de tareas
    dibujo.rounded_rectangle(
        [(24, 24), (488, 488)],
        radius=96,
        fill=(255, 255, 255, 255),
        outline=(195, 212, 228, 255),
        width=8,
    )

    # Panel trasero de cristal (#dde7f0)
    dibujo.polygon(
        [(224, 112), (404, 56), (404, 366), (224, 434)],
        fill=(221, 231, 240, 255),
    )
    # Brillo superior trasero
    dibujo.polygon(
        [(224, 112), (404, 56), (404, 92), (224, 148)],
        fill=(235, 242, 248, 255),
    )

    # Panel delantero de cristal (#7c9ab8 / #aabfd4 con buen contraste a 16px)
    dibujo.polygon(
        [(108, 138), (308, 60), (308, 382), (108, 456)],
        fill=(152, 180, 208, 255),
    )
    # Reflejo diagonal en el cristal delantero
    dibujo.line([(108, 138), (308, 60)], fill=(214, 228, 242, 255), width=10)
    # Franja inferior azul marino institucional (#1f3864)
    dibujo.rounded_rectangle(
        [(96, 432), (416, 456)],
        radius=12,
        fill=(31, 56, 100, 255),
    )

    base_256 = lienzo.resize((256, 256), Image.Resampling.LANCZOS)
    RUTA_ICONO.parent.mkdir(parents=True, exist_ok=True)
    base_256.save(
        RUTA_ICONO,
        format="ICO",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
    return RUTA_ICONO


def construir_ejecutable_portable(ruta_icono: Path) -> Path:
    """Empaqueta VidrieriaCentral.exe y sus recursos con PyInstaller (--onedir)."""
    if CARPETA_PORTABLE.exists():
        shutil.rmtree(CARPETA_PORTABLE)
    carpeta_pyinstaller = CARPETA_DIST / "VidrieriaCentral"
    if carpeta_pyinstaller.exists():
        shutil.rmtree(carpeta_pyinstaller)

    comando = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onedir",
        "--noconsole",
        "--name",
        "VidrieriaCentral",
        "--icon",
        str(ruta_icono),
        "--add-data",
        f"{RAIZ / 'static'};static",
        "--exclude-module",
        "tkinter",
        "--exclude-module",
        "sqlite3",
        "--exclude-module",
        "unittest",
        "--exclude-module",
        "test",
        "--distpath",
        str(CARPETA_DIST),
        "--workpath",
        str(CARPETA_BUILD / "pyinstaller"),
        "--specpath",
        str(CARPETA_BUILD),
        str(RAIZ / "escritorio.py"),
    ]
    subprocess.run(comando, cwd=str(RAIZ), check=True)

    carpeta_pyinstaller.rename(CARPETA_PORTABLE)

    leeme = (
        "VIDRIERÍA CENTRAL — PRESUPUESTOS (VERSIÓN PORTABLE)\n"
        "===================================================\n\n"
        "1. Haz doble clic en 'VidrieriaCentral.exe' para abrir el programa.\n"
        "2. No necesitas instalar Python ni abrir ningún navegador aparte.\n"
        "3. Los presupuestos en PDF se guardan ordenados por mes en la carpeta\n"
        "   'Presupuestos' que se crea automáticamente aquí mismo.\n"
    )
    (CARPETA_PORTABLE / "LEEME.txt").write_text(leeme, encoding="utf-8")
    return CARPETA_PORTABLE


def _compilar_csharp(
    codigo_cs: str,
    ruta_salida_exe: Path,
    ruta_icono: Path,
    recursos: list[str] | None = None,
) -> None:
    """Compila un ejecutable nativo Windows (.NET Framework 4.x) con csc.exe."""
    if not RUTA_CSC.exists():
        raise FileNotFoundError(f"No se encontró el compilador C# de Windows en {RUTA_CSC}")

    CARPETA_BUILD.mkdir(parents=True, exist_ok=True)
    archivo_cs = CARPETA_BUILD / f"{ruta_salida_exe.stem}.cs"
    archivo_cs.write_text(codigo_cs, encoding="utf-8-sig")

    cmd = [
        str(RUTA_CSC),
        "/nologo",
        "/target:winexe",
        "/optimize+",
        f"/out:{ruta_salida_exe}",
        f"/win32icon:{ruta_icono}",
        "/r:System.dll",
        "/r:System.Drawing.dll",
        "/r:System.Windows.Forms.dll",
        "/r:System.IO.Compression.dll",
        "/r:System.IO.Compression.FileSystem.dll",
    ]
    for rec in recursos or []:
        cmd.append(f"/resource:{rec}")
    cmd.append(str(archivo_cs))

    subprocess.run(cmd, cwd=str(RAIZ), check=True)


def construir_instalador_unico(carpeta_portable: Path, ruta_icono: Path) -> Path:
    """Genera Desinstalar.exe y empaqueta todo dentro de Instalador_VidrieriaCentral.exe."""
    ruta_desinstalador = carpeta_portable / "Desinstalar.exe"
    _compilar_csharp(CODIGO_CS_DESINSTALADOR, ruta_desinstalador, ruta_icono)

    ruta_zip = CARPETA_BUILD / "paquete_portable.zip"
    if ruta_zip.exists():
        ruta_zip.unlink()

    with zipfile.ZipFile(ruta_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for archivo in sorted(carpeta_portable.rglob("*")):
            if archivo.is_file():
                rel = archivo.relative_to(carpeta_portable).as_posix()
                zf.write(archivo, arcname=rel)

    if RUTA_INSTALADOR.exists():
        RUTA_INSTALADOR.unlink()

    _compilar_csharp(
        CODIGO_CS_INSTALADOR,
        RUTA_INSTALADOR,
        ruta_icono,
        recursos=[f"{ruta_zip},VidrieriaCentral.Paquete.zip"],
    )
    return RUTA_INSTALADOR


def construir_lanzador_raiz(ruta_icono: Path) -> Path:
    """Compila VidrieriaCentral.exe en la raíz para abrir siempre el código más reciente."""
    if RUTA_LANZADOR_RAIZ.exists():
        RUTA_LANZADOR_RAIZ.unlink()
    _compilar_csharp(CODIGO_CS_LANZADOR, RUTA_LANZADOR_RAIZ, ruta_icono)
    return RUTA_LANZADOR_RAIZ


def main() -> None:
    print("1/4 Generando icono oficial de Vidriería Central...")
    icono = generar_icono_oficial()
    print(f"    Icono listo: {icono}")

    print("2/4 Compilando lanzador directo en la raíz (siempre actualizado)...")
    lanzador = construir_lanzador_raiz(icono)
    print(f"    Lanzador listo: {lanzador}")

    print("3/4 Construyendo carpeta portable con motor Chromium (WebView2)...")
    portable = construir_ejecutable_portable(icono)
    print(f"    Carpeta portable lista: {portable}")

    print("4/4 Construyendo instalador todo-en-uno para Windows...")
    instalador = construir_instalador_unico(portable, icono)
    tam_mb = instalador.stat().st_size / (1024 * 1024)
    print(f"    Instalador listo: {instalador} ({tam_mb:.1f} MB)")


if __name__ == "__main__":
    main()
