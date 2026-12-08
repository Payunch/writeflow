using System;
using System.Collections.Generic;
using System.Drawing;
using System.IO;
using System.Net;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Web.Script.Serialization;
using System.Windows.Forms;

namespace WriteFlowWindows
{
    static class Program
    {
        [STAThread]
        static void Main()
        {
            ServicePointManager.SecurityProtocol = SecurityProtocolType.Tls12;
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Application.Run(new TrayAppContext());
        }
    }

    public class HotkeyWindow : NativeWindow, IDisposable
    {
        public const int WM_HOTKEY = 0x0312;
        public event Action HotkeyPressed;

        public HotkeyWindow()
        {
            CreateHandle(new CreateParams());
        }

        protected override void WndProc(ref Message m)
        {
            if (m.Msg == WM_HOTKEY && HotkeyPressed != null)
            {
                HotkeyPressed();
            }
            base.WndProc(ref m);
        }

        public void Dispose()
        {
            DestroyHandle();
        }
    }

    public class TrayAppContext : ApplicationContext
    {
        private const string ApiBase = "http://127.0.0.1:8001/api/v1";
        private const int HOTKEY_ID = 9001;
        private const uint MOD_CONTROL = 0x0002;
        private const uint MOD_SHIFT = 0x0004;
        private const uint VK_G = 0x47;

        [DllImport("user32.dll")]
        private static extern bool RegisterHotKey(IntPtr hWnd, int id, uint fsModifiers, uint vk);

        [DllImport("user32.dll")]
        private static extern bool UnregisterHotKey(IntPtr hWnd, int id);

        [DllImport("user32.dll")]
        private static extern IntPtr GetForegroundWindow();

        [DllImport("user32.dll")]
        private static extern bool SetForegroundWindow(IntPtr hWnd);

        private readonly NotifyIcon _trayIcon;
        private readonly HotkeyWindow _hotkeyWindow;
        private readonly string _tokenPath;
        private string _token;
        private string _mode = "fluent";
        private readonly JavaScriptSerializer _json = new JavaScriptSerializer();

        public TrayAppContext()
        {
            string appDir = Path.Combine(
                Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData),
                "WriteFlow"
            );
            Directory.CreateDirectory(appDir);
            _tokenPath = Path.Combine(appDir, "token.txt");
            if (File.Exists(_tokenPath))
            {
                _token = File.ReadAllText(_tokenPath).Trim();
            }

            _trayIcon = new NotifyIcon
            {
                Icon = SystemIcons.Application,
                Text = "WriteFlow AI (Ctrl+Shift+G to check selected text)",
                Visible = true,
                ContextMenuStrip = BuildMenu()
            };
            _trayIcon.DoubleClick += (s, e) => ShowLoginDialog();

            _hotkeyWindow = new HotkeyWindow();
            _hotkeyWindow.HotkeyPressed += OnHotkeyPressed;
            if (!RegisterHotKey(_hotkeyWindow.Handle, HOTKEY_ID, MOD_CONTROL | MOD_SHIFT, VK_G))
            {
                _trayIcon.ShowBalloonTip(3000, "WriteFlow AI", "Could not register Ctrl+Shift+G hotkey.", ToolTipIcon.Warning);
            }
            else
            {
                _trayIcon.ShowBalloonTip(2500, "WriteFlow AI", "Running in tray. Select text anywhere and press Ctrl+Shift+G.", ToolTipIcon.Info);
            }
        }

        private ContextMenuStrip BuildMenu()
        {
            var menu = new ContextMenuStrip();
            menu.Items.Add("Check Selected Text (Ctrl+Shift+G)", null, (s, e) => OnHotkeyPressed());

            var modeMenu = new ToolStripMenuItem("Mode");
            foreach (string m in new[] { "fluent", "professional", "concise" })
            {
                string modeCopy = m;
                var item = new ToolStripMenuItem(modeCopy) { Checked = (_mode == modeCopy) };
                item.Click += (s, e) =>
                {
                    _mode = modeCopy;
                    foreach (ToolStripMenuItem sub in modeMenu.DropDownItems)
                        sub.Checked = (sub.Text == _mode);
                };
                modeMenu.DropDownItems.Add(item);
            }
            menu.Items.Add(modeMenu);

            menu.Items.Add("Sign In...", null, (s, e) => ShowLoginDialog());
            menu.Items.Add(new ToolStripSeparator());
            menu.Items.Add("Exit", null, (s, e) => ExitApp());
            return menu;
        }

        private void OnHotkeyPressed()
        {
            if (string.IsNullOrEmpty(_token))
            {
                ShowLoginDialog();
                if (string.IsNullOrEmpty(_token)) return;
            }

            IntPtr targetWindow = GetForegroundWindow();
            string previousClipboard = "";
            try
            {
                if (Clipboard.ContainsText()) previousClipboard = Clipboard.GetText();
                Clipboard.Clear();
            }
            catch { }

            SendKeys.SendWait("^c");
            Thread.Sleep(180);

            string selectedText = "";
            try
            {
                if (Clipboard.ContainsText()) selectedText = Clipboard.GetText();
            }
            catch { }

            if (string.IsNullOrWhiteSpace(selectedText))
            {
                _trayIcon.ShowBalloonTip(2000, "WriteFlow AI", "No text selected. Highlight text first, then press Ctrl+Shift+G.", ToolTipIcon.Info);
                return;
            }

            try
            {
                var result = CallCheckApi(selectedText, _mode);
                string corrected = result.ContainsKey("corrected_text") && result["corrected_text"] != null
                    ? result["corrected_text"].ToString()
                    : selectedText;

                int issueCount = 0;
                if (result.ContainsKey("issues") && result["issues"] is System.Collections.ICollection)
                {
                    issueCount = ((System.Collections.ICollection)result["issues"]).Count;
                }

                ShowResultPopup(selectedText, corrected, issueCount, targetWindow, previousClipboard);
            }
            catch (WebException ex)
            {
                var resp = ex.Response as HttpWebResponse;
                if (resp != null && resp.StatusCode == HttpStatusCode.Unauthorized)
                {
                    _token = null;
                    if (File.Exists(_tokenPath)) File.Delete(_tokenPath);
                    _trayIcon.ShowBalloonTip(3000, "WriteFlow AI", "Session expired. Please sign in again.", ToolTipIcon.Warning);
                    ShowLoginDialog();
                }
                else
                {
                    MessageBox.Show("WriteFlow API error: " + ex.Message, "WriteFlow AI", MessageBoxButtons.OK, MessageBoxIcon.Error);
                }
            }
            catch (Exception ex)
            {
                MessageBox.Show("Error: " + ex.Message, "WriteFlow AI", MessageBoxButtons.OK, MessageBoxIcon.Error);
            }
        }

        private Dictionary<string, object> CallCheckApi(string text, string mode)
        {
            var req = (HttpWebRequest)WebRequest.Create(ApiBase + "/check");
            req.Method = "POST";
            req.ContentType = "application/json";
            req.Headers["Authorization"] = "Bearer " + _token;

            string payload = _json.Serialize(new Dictionary<string, object>
            {
                { "text", text },
                { "mode", mode }
            });
            byte[] bytes = Encoding.UTF8.GetBytes(payload);
            using (var stream = req.GetRequestStream())
            {
                stream.Write(bytes, 0, bytes.Length);
            }

            using (var resp = (HttpWebResponse)req.GetResponse())
            using (var reader = new StreamReader(resp.GetResponseStream(), Encoding.UTF8))
            {
                string body = reader.ReadToEnd();
                return _json.Deserialize<Dictionary<string, object>>(body);
            }
        }

        private void ShowResultPopup(string original, string corrected, int issueCount, IntPtr targetWindow, string previousClipboard)
        {
            var form = new Form
            {
                Text = string.Format("WriteFlow AI ({0}) — {1} issue(s)", _mode, issueCount),
                Width = 520,
                Height = 320,
                StartPosition = FormStartPosition.CenterScreen,
                TopMost = true,
                FormBorderStyle = FormBorderStyle.FixedDialog,
                MaximizeBox = false
            };

            var box = new TextBox
            {
                Multiline = true,
                ScrollBars = ScrollBars.Vertical,
                Dock = DockStyle.Fill,
                Font = new Font("Segoe UI", 10),
                Text = corrected
            };

            var panel = new FlowLayoutPanel
            {
                Dock = DockStyle.Bottom,
                Height = 45,
                FlowDirection = FlowDirection.RightToLeft,
                Padding = new Padding(8)
            };

            var btnReplace = new Button { Text = "Accept & Replace", Width = 130, Height = 28 };
            var btnCopy = new Button { Text = "Copy", Width = 80, Height = 28 };
            var btnClose = new Button { Text = "Close", Width = 80, Height = 28 };

            btnReplace.Click += (s, e) =>
            {
                Clipboard.SetText(box.Text);
                form.Close();
                if (targetWindow != IntPtr.Zero)
                {
                    SetForegroundWindow(targetWindow);
                    Thread.Sleep(120);
                    SendKeys.SendWait("^v");
                }
            };

            btnCopy.Click += (s, e) =>
            {
                Clipboard.SetText(box.Text);
                form.Close();
            };

            btnClose.Click += (s, e) =>
            {
                if (!string.IsNullOrEmpty(previousClipboard))
                {
                    try { Clipboard.SetText(previousClipboard); } catch { }
                }
                form.Close();
            };

            panel.Controls.Add(btnClose);
            panel.Controls.Add(btnCopy);
            panel.Controls.Add(btnReplace);

            form.Controls.Add(box);
            form.Controls.Add(panel);
            form.ShowDialog();
        }

        private void ShowLoginDialog()
        {
            var form = new Form
            {
                Text = "Sign in to WriteFlow AI",
                Width = 360,
                Height = 200,
                StartPosition = FormStartPosition.CenterScreen,
                TopMost = true,
                FormBorderStyle = FormBorderStyle.FixedDialog,
                MaximizeBox = false,
                MinimizeBox = false
            };

            var lblEmail = new Label { Text = "Email:", Left = 16, Top = 20, Width = 80 };
            var txtEmail = new TextBox { Left = 100, Top = 18, Width = 225 };
            var lblPass = new Label { Text = "Password:", Left = 16, Top = 55, Width = 80 };
            var txtPass = new TextBox { Left = 100, Top = 53, Width = 225, UseSystemPasswordChar = true };
            var btnLogin = new Button { Text = "Sign In", Left = 245, Top = 100, Width = 80, Height = 28 };

            btnLogin.Click += (s, e) =>
            {
                try
                {
                    var req = (HttpWebRequest)WebRequest.Create(ApiBase + "/auth/login");
                    req.Method = "POST";
                    req.ContentType = "application/json";
                    string payload = _json.Serialize(new Dictionary<string, string>
                    {
                        { "email", txtEmail.Text.Trim() },
                        { "password", txtPass.Text }
                    });
                    byte[] bytes = Encoding.UTF8.GetBytes(payload);
                    using (var stream = req.GetRequestStream())
                    {
                        stream.Write(bytes, 0, bytes.Length);
                    }
                    using (var resp = (HttpWebResponse)req.GetResponse())
                    using (var reader = new StreamReader(resp.GetResponseStream(), Encoding.UTF8))
                    {
                        var data = _json.Deserialize<Dictionary<string, object>>(reader.ReadToEnd());
                        _token = data["access_token"].ToString();
                        File.WriteAllText(_tokenPath, _token);
                        form.Close();
                        _trayIcon.ShowBalloonTip(2000, "WriteFlow AI", "Signed in! Press Ctrl+Shift+G on any selected text.", ToolTipIcon.Info);
                    }
                }
                catch (Exception ex)
                {
                    MessageBox.Show("Login failed: " + ex.Message, "WriteFlow AI", MessageBoxButtons.OK, MessageBoxIcon.Error);
                }
            };

            form.Controls.AddRange(new Control[] { lblEmail, txtEmail, lblPass, txtPass, btnLogin });
            form.AcceptButton = btnLogin;
            form.ShowDialog();
        }

        private void ExitApp()
        {
            UnregisterHotKey(_hotkeyWindow.Handle, HOTKEY_ID);
            _hotkeyWindow.Dispose();
            _trayIcon.Visible = false;
            Application.Exit();
        }
    }
}
