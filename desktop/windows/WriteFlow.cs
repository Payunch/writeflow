using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.IO;
using System.Net;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Windows.Automation;
using System.Windows.Automation.Text;
using System.Windows.Forms;
using Microsoft.Win32;

namespace WriteFlowWindows
{
    static class Program
    {
        [DllImport("user32.dll")]
        private static extern bool SetProcessDPIAware();

        [STAThread]
        static void Main()
        {
            try { SetProcessDPIAware(); } catch { }
            ServicePointManager.SecurityProtocol = SecurityProtocolType.Tls12;
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Application.Run(new TrayAppContext());
        }
    }

    public class LocalIssue
    {
        public string Category;
        public string Message;
        public int Offset;
        public int Length;
        public string Original;
        public string Replacement;
    }

    public class UnderlineSpan
    {
        public Rectangle Bounds;
        public string Category;
        public LocalIssue Issue;
    }

    public static class LearnedRuleStore
    {
        private static readonly object _lock = new object();
        private static readonly JavaScriptSerializer _json = new JavaScriptSerializer();
        private static string _appDir = "";
        private static Dictionary<string, string> _personal = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        private static Dictionary<string, string> _cloud = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        private static HashSet<string> _ignored = new HashSet<string>(StringComparer.OrdinalIgnoreCase);

        public static void Init(string appDir)
        {
            _appDir = appDir;
            LoadFile(Path.Combine(_appDir, "personal_rules.json"), _personal);
            LoadFile(Path.Combine(_appDir, "cloud_rules.json"), _cloud);
            LoadIgnored(Path.Combine(_appDir, "personal_dict.json"));
        }

        private static void LoadIgnored(string path)
        {
            try
            {
                if (!File.Exists(path)) return;
                var items = _json.Deserialize<List<string>>(File.ReadAllText(path, Encoding.UTF8));
                if (items == null) return;
                lock (_lock)
                {
                    foreach (var w in items) if (!string.IsNullOrWhiteSpace(w)) _ignored.Add(w.Trim());
                }
            }
            catch { }
        }

        public static bool IsIgnored(string word)
        {
            if (string.IsNullOrWhiteSpace(word)) return false;
            lock (_lock) return _ignored.Contains(word.Trim());
        }

        public static void IgnoreWord(string word)
        {
            if (string.IsNullOrWhiteSpace(word)) return;
            lock (_lock)
            {
                _ignored.Add(word.Trim());
                try
                {
                    if (!string.IsNullOrEmpty(_appDir))
                        File.WriteAllText(Path.Combine(_appDir, "personal_dict.json"), _json.Serialize(new List<string>(_ignored)), Encoding.UTF8);
                }
                catch { }
            }
        }

        public static void RemovePersonal(string key)
        {
            if (string.IsNullOrWhiteSpace(key)) return;
            lock (_lock)
            {
                if (_personal.Remove(key.Trim()))
                {
                    try
                    {
                        if (!string.IsNullOrEmpty(_appDir))
                            File.WriteAllText(Path.Combine(_appDir, "personal_rules.json"), _json.Serialize(_personal), Encoding.UTF8);
                    }
                    catch { }
                }
            }
        }

        public static Dictionary<string, string> GetPersonalSnapshot()
        {
            lock (_lock) return new Dictionary<string, string>(_personal, StringComparer.OrdinalIgnoreCase);
        }

        private static void LoadFile(string path, Dictionary<string, string> target)
        {
            try
            {
                if (!File.Exists(path)) return;
                var data = _json.Deserialize<Dictionary<string, string>>(File.ReadAllText(path, Encoding.UTF8));
                if (data == null) return;
                lock (_lock)
                {
                    foreach (var kv in data)
                    {
                        if (!string.IsNullOrWhiteSpace(kv.Key) && !string.IsNullOrWhiteSpace(kv.Value))
                            target[kv.Key.Trim()] = kv.Value.Trim();
                    }
                }
            }
            catch { }
        }

        public static void RememberPersonal(string orig, string rep)
        {
            if (string.IsNullOrWhiteSpace(orig) || string.IsNullOrWhiteSpace(rep)) return;
            string k = orig.Trim();
            string v = rep.Trim();
            if (k.Equals(v, StringComparison.OrdinalIgnoreCase) || k.Split(' ').Length > 4 || k.Length < 2) return;
            lock (_lock)
            {
                _personal[k] = v;
                try
                {
                    if (!string.IsNullOrEmpty(_appDir))
                        File.WriteAllText(Path.Combine(_appDir, "personal_rules.json"), _json.Serialize(_personal), Encoding.UTF8);
                }
                catch { }
            }
        }

        public static Dictionary<string, string> GetSnapshot()
        {
            lock (_lock)
            {
                var merged = new Dictionary<string, string>(_cloud, StringComparer.OrdinalIgnoreCase);
                foreach (var kv in _personal) merged[kv.Key] = kv.Value;
                return merged;
            }
        }

        public static void SyncCloudRulesAsync(string apiBase)
        {
            ThreadPool.QueueUserWorkItem(_ =>
            {
                try
                {
                    var req = (HttpWebRequest)WebRequest.Create(apiBase + "/rules");
                    req.Timeout = 8000;
                    using (var resp = (HttpWebResponse)req.GetResponse())
                    using (var reader = new StreamReader(resp.GetResponseStream(), Encoding.UTF8))
                    {
                        var root = _json.Deserialize<Dictionary<string, object>>(reader.ReadToEnd());
                        var arr = root != null && root.ContainsKey("rules") ? root["rules"] as System.Collections.IEnumerable : null;
                        if (arr == null) return;
                        var next = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
                        foreach (var item in arr)
                        {
                            var d = item as Dictionary<string, object>;
                            if (d != null && d.ContainsKey("original") && d.ContainsKey("replacement"))
                            {
                                string o = (d["original"] ?? "").ToString().Trim();
                                string r = (d["replacement"] ?? "").ToString().Trim();
                                if (!string.IsNullOrEmpty(o) && !string.IsNullOrEmpty(r)) next[o] = r;
                            }
                        }
                        lock (_lock)
                        {
                            _cloud = next;
                            if (!string.IsNullOrEmpty(_appDir))
                                File.WriteAllText(Path.Combine(_appDir, "cloud_rules.json"), _json.Serialize(_cloud), Encoding.UTF8);
                        }
                    }
                }
                catch { }
            });
        }

        public static void SyncLearnAsync(string apiBase, string token, string original, string corrected, string mode)
        {
            if (string.IsNullOrEmpty(token) || string.IsNullOrWhiteSpace(original) || string.IsNullOrWhiteSpace(corrected)) return;
            ThreadPool.QueueUserWorkItem(_ =>
            {
                try
                {
                    var req = (HttpWebRequest)WebRequest.Create(apiBase + "/learn");
                    req.Method = "POST";
                    req.Timeout = 8000;
                    req.ContentType = "application/json";
                    req.Headers["Authorization"] = "Bearer " + token;
                    string payload = _json.Serialize(new Dictionary<string, object>
                    {
                        { "original", original }, { "corrected", corrected }, { "mode", mode }
                    });
                    byte[] bytes = Encoding.UTF8.GetBytes(payload);
                    using (var stream = req.GetRequestStream()) stream.Write(bytes, 0, bytes.Length);
                    using (var resp = (HttpWebResponse)req.GetResponse()) { }
                }
                catch { }
            });
        }

        public static void SyncDictionaryWordAsync(string apiBase, string token, string word)
        {
            if (string.IsNullOrEmpty(token) || string.IsNullOrWhiteSpace(word)) return;
            ThreadPool.QueueUserWorkItem(_ =>
            {
                try
                {
                    var req = (HttpWebRequest)WebRequest.Create(apiBase + "/dictionary");
                    req.Method = "POST";
                    req.Timeout = 8000;
                    req.ContentType = "application/json";
                    req.Headers["Authorization"] = "Bearer " + token;
                    string payload = _json.Serialize(new Dictionary<string, object> { { "word", word.Trim() } });
                    byte[] bytes = Encoding.UTF8.GetBytes(payload);
                    using (var stream = req.GetRequestStream()) stream.Write(bytes, 0, bytes.Length);
                    using (var resp = (HttpWebResponse)req.GetResponse()) { }
                }
                catch { }
            });
        }

        public static void SyncPreferencesAsync(string apiBase, string token)
        {
            if (string.IsNullOrEmpty(token)) return;
            ThreadPool.QueueUserWorkItem(_ =>
            {
                try
                {
                    var req = (HttpWebRequest)WebRequest.Create(apiBase + "/preferences");
                    req.Timeout = 8000;
                    req.Headers["Authorization"] = "Bearer " + token;
                    using (var resp = (HttpWebResponse)req.GetResponse())
                    using (var reader = new StreamReader(resp.GetResponseStream(), Encoding.UTF8))
                    {
                        var data = _json.Deserialize<Dictionary<string, object>>(reader.ReadToEnd());
                        if (data != null)
                        {
                            var rules = data.ContainsKey("rules") ? data["rules"] as Dictionary<string, object> : null;
                            var ignored = data.ContainsKey("ignored") ? data["ignored"] as System.Collections.IEnumerable : null;
                            lock (_lock)
                            {
                                if (rules != null)
                                {
                                    foreach (var kv in rules)
                                    {
                                        if (!string.IsNullOrWhiteSpace(kv.Key) && kv.Value != null)
                                            _personal[kv.Key.Trim()] = kv.Value.ToString().Trim();
                                    }
                                    if (!string.IsNullOrEmpty(_appDir))
                                        File.WriteAllText(Path.Combine(_appDir, "personal_rules.json"), _json.Serialize(_personal), Encoding.UTF8);
                                }
                                if (ignored != null)
                                {
                                    foreach (var item in ignored)
                                    {
                                        string w = (item ?? "").ToString().Trim();
                                        if (!string.IsNullOrEmpty(w)) _ignored.Add(w);
                                    }
                                    if (!string.IsNullOrEmpty(_appDir))
                                        File.WriteAllText(Path.Combine(_appDir, "personal_dict.json"), _json.Serialize(new List<string>(_ignored)), Encoding.UTF8);
                                }
                            }
                        }
                    }
                }
                catch { }
            });
        }

        public static void PushPreferencesAsync(string apiBase, string token)
        {
            if (string.IsNullOrEmpty(token)) return;
            ThreadPool.QueueUserWorkItem(_ =>
            {
                try
                {
                    Dictionary<string, string> rulesCopy;
                    List<string> ignoredCopy;
                    lock (_lock)
                    {
                        rulesCopy = new Dictionary<string, string>(_personal, StringComparer.OrdinalIgnoreCase);
                        ignoredCopy = new List<string>(_ignored);
                    }
                    var req = (HttpWebRequest)WebRequest.Create(apiBase + "/preferences");
                    req.Method = "PUT";
                    req.Timeout = 8000;
                    req.ContentType = "application/json";
                    req.Headers["Authorization"] = "Bearer " + token;
                    string payload = _json.Serialize(new Dictionary<string, object>
                    {
                        { "rules", rulesCopy },
                        { "ignored", ignoredCopy }
                    });
                    byte[] bytes = Encoding.UTF8.GetBytes(payload);
                    using (var stream = req.GetRequestStream()) stream.Write(bytes, 0, bytes.Length);
                    using (var resp = (HttpWebResponse)req.GetResponse()) { }
                }
                catch { }
            });
        }
    }

    public static class LocalOfflineEngine
    {
        private static System.Windows.Controls.TextBox _spellBox;
        private static readonly HashSet<string> TechWhitelist = new HashSet<string>(StringComparer.OrdinalIgnoreCase)
        {
            "WriteFlow", "GitHub", "API", "APIs", "JWT", "SQLite", "Ollama", "ONNX", "Nginx", "FastAPI", "repo", "repos"
        };

        private static void EnsureSpellBox()
        {
            if (_spellBox != null) return;
            _spellBox = new System.Windows.Controls.TextBox();
            _spellBox.SpellCheck.IsEnabled = true;
        }

        private static readonly Dictionary<string, string> TypoMap = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase)
        {
            { "teh", "the" }, { "propeerlyy", "properly" }, { "properlly", "properly" },
            { "neeed", "need" }, { "mising", "missing" }, { "anaylyze", "analyze" },
            { "exploared", "explored" }, { "whay", "why" }, { "becuase", "because" },
            { "becaise", "because" }, { "grammer", "grammar" }, { "recieve", "receive" },
            { "seperate", "separate" }, { "definately", "definitely" }, { "occured", "occurred" },
            { "untill", "until" }, { "acheive", "achieve" }, { "beleive", "believe" },
            { "wierd", "weird" }, { "thier", "their" }, { "freind", "friend" },
            { "writting", "writing" }, { "runing", "running" }, { "comming", "coming" },
            { "dont", "don't" }, { "wasnt", "wasn't" }, { "didnt", "didn't" },
            { "doesnt", "doesn't" }, { "cant", "can't" }, { "wont", "won't" },
            { "havent", "haven't" }, { "hasnt", "hasn't" }, { "isnt", "isn't" },
            { "arent", "aren't" }, { "werent", "weren't" }, { "shouldnt", "shouldn't" },
            { "couldnt", "couldn't" }, { "wouldnt", "wouldn't" }, { "ive", "I've" },
            { "im", "I'm" }, { "evevn", "even" }, { "okey", "Okay" },
            { "grammeer", "grammar" }, { "englissh", "English" },
            { "rmemeber", "remember" }, { "workds", "words" }, { "saome", "some" },
            { "conmon", "common" }, { "grammtical", "grammatical" }, { "nened", "need" },
            { "predsferefese", "preferences" }
        };

        private static readonly KeyValuePair<string, string>[] PhraseRules = new KeyValuePair<string, string>[]
        {
            new KeyValuePair<string, string>(@"\bin order to\b", "to"),
            new KeyValuePair<string, string>(@"\bat this point in time\b", "now"),
            new KeyValuePair<string, string>(@"\bdue to the fact that\b", "because"),
            new KeyValuePair<string, string>(@"\bfor the purpose of\b", "to"),
            new KeyValuePair<string, string>(@"\ba large number of\b", "many"),
            new KeyValuePair<string, string>(@"\bhas the ability to\b", "can"),
            new KeyValuePair<string, string>(@"\bmake a decision\b", "decide"),
            new KeyValuePair<string, string>(@"\btry to solved\b", "tried to solve"),
            new KeyValuePair<string, string>(@"\bto teacher\b", "to teach"),
            new KeyValuePair<string, string>(@"\blet see\b", "let's see")
        };

        public static List<LocalIssue> Check(string text)
        {
            var issues = new List<LocalIssue>();
            if (string.IsNullOrWhiteSpace(text)) return issues;

            // 1. "still not worked" -> "still not working"
            foreach (Match m in Regex.Matches(text, @"(?<!has\s)(?<!have\s)(?<!had\s)\b(still\s+not\s+worked)\b([,;]?)", RegexOptions.IgnoreCase))
            {
                string orig = m.Groups[1].Value;
                string punct = m.Groups[2].Value;
                string rep = (char.IsUpper(orig[0]) ? "Still not working" : "still not working") + (punct == "," ? "." : punct);
                issues.Add(new LocalIssue
                {
                    Category = "Correctness",
                    Message = "Use '" + rep + "' instead of '" + m.Value + "'.",
                    Offset = m.Index,
                    Length = m.Length,
                    Original = m.Value,
                    Replacement = rep
                });
            }

            // 2. "wasn't worked" / "was not worked" -> "didn't work"
            foreach (Match m in Regex.Matches(text, @"\b(wasn't|wasnt|was\s+not|weren't|werent|were\s+not)\s+(worked|work)\b", RegexOptions.IgnoreCase))
            {
                string aux = m.Groups[1].Value;
                string rep = char.IsUpper(aux[0]) ? "Didn't work" : "didn't work";
                issues.Add(new LocalIssue
                {
                    Category = "Correctness",
                    Message = "Use '" + rep + "' instead of '" + m.Value + "'.",
                    Offset = m.Index,
                    Length = m.Length,
                    Original = m.Value,
                    Replacement = rep
                });
            }

            foreach (Match m in Regex.Matches(text, @"\bwhat\s+the\s+happened\b", RegexOptions.IgnoreCase))
            {
                string rep = char.IsUpper(m.Value[0]) ? "What happened" : "what happened";
                issues.Add(new LocalIssue
                {
                    Category = "Correctness",
                    Message = "Remove extra 'the': '" + rep + "'.",
                    Offset = m.Index,
                    Length = m.Length,
                    Original = m.Value,
                    Replacement = rep
                });
            }

            foreach (Match m in Regex.Matches(text, @"\b(need|needs|needed|want|wants|wanted|try|tried|have|has|had)\s+to\s+verified\b", RegexOptions.IgnoreCase))
            {
                string rep = m.Groups[1].Value + " to verify";
                issues.Add(new LocalIssue
                {
                    Category = "Correctness",
                    Message = "Use base verb after 'to': '" + rep + "'.",
                    Offset = m.Index,
                    Length = m.Length,
                    Original = m.Value,
                    Replacement = rep
                });
            }

            // 2b. Auxiliary + wrong tense: "don't made" -> "don't make", "didn't worked" -> "didn't work", etc.
            var auxPairs = new KeyValuePair<string, string>[]
            {
                new KeyValuePair<string, string>("made", "make"),
                new KeyValuePair<string, string>("worked", "work"),
                new KeyValuePair<string, string>("saw", "see"),
                new KeyValuePair<string, string>("went", "go"),
                new KeyValuePair<string, string>("had", "have"),
                new KeyValuePair<string, string>("did", "do"),
                new KeyValuePair<string, string>("took", "take"),
                new KeyValuePair<string, string>("wrote", "write"),
                new KeyValuePair<string, string>("tried", "try"),
                new KeyValuePair<string, string>("showed", "show"),
                new KeyValuePair<string, string>("knew", "know"),
                new KeyValuePair<string, string>("came", "come"),
                new KeyValuePair<string, string>("got", "get"),
                new KeyValuePair<string, string>("told", "tell"),
                new KeyValuePair<string, string>("gave", "give"),
                new KeyValuePair<string, string>("found", "find"),
                new KeyValuePair<string, string>("felt", "feel"),
                new KeyValuePair<string, string>("thought", "think")
            };
            foreach (var pair in auxPairs)
            {
                foreach (Match m in Regex.Matches(text, @"\b(don't|do\s+not|didn't|did\s+not|doesn't|does\s+not|can't|cannot|won't|will\s+not)\s+" + pair.Key + @"\b", RegexOptions.IgnoreCase))
                {
                    string rep = m.Groups[1].Value + " " + pair.Value;
                    issues.Add(new LocalIssue
                    {
                        Category = "Correctness",
                        Message = "Use base verb '" + pair.Value + "' after '" + m.Groups[1].Value + "'.",
                        Offset = m.Index,
                        Length = m.Length,
                        Original = m.Value,
                        Replacement = rep
                    });
                }
            }

            // 2c. "was not see" -> "was not seen" / "wasn't seen", "its wad" -> "it was"
            foreach (Match m in Regex.Matches(text, @"\b(was\s+not|wasn't|were\s+not|weren't)\s+see\b", RegexOptions.IgnoreCase))
            {
                string rep = m.Groups[1].Value + " seen";
                issues.Add(new LocalIssue
                {
                    Category = "Correctness",
                    Message = "Use '" + rep + "' instead of '" + m.Value + "'.",
                    Offset = m.Index,
                    Length = m.Length,
                    Original = m.Value,
                    Replacement = rep
                });
            }
            foreach (Match m in Regex.Matches(text, @"\bits\s+wad\b", RegexOptions.IgnoreCase))
            {
                string rep = char.IsUpper(m.Value[0]) ? "It was" : "it was";
                issues.Add(new LocalIssue
                {
                    Category = "Correctness",
                    Message = "Did you mean '" + rep + "'?",
                    Offset = m.Index,
                    Length = m.Length,
                    Original = m.Value,
                    Replacement = rep
                });
            }

            // 2d. Space before punctuation ("so ," -> "so,")
            foreach (Match m in Regex.Matches(text, @"(?<=\S)\s+([,;:.!?])"))
            {
                issues.Add(new LocalIssue
                {
                    Category = "Correctness",
                    Message = "Remove extra space before '" + m.Groups[1].Value + "'.",
                    Offset = m.Index,
                    Length = m.Length,
                    Original = m.Value,
                    Replacement = m.Groups[1].Value
                });
            }

            // 2e. Sentence-initial "ok " -> "Okay, "
            foreach (Match m in Regex.Matches(text, @"(?:^|(?<=[.!?]\s+))ok\b(?!ay)", RegexOptions.IgnoreCase))
            {
                issues.Add(new LocalIssue
                {
                    Category = "Correctness",
                    Message = "Capitalize and punctuate: 'Okay,'",
                    Offset = m.Index,
                    Length = m.Length,
                    Original = m.Value,
                    Replacement = "Okay,"
                });
            }

            // 2f. Common English grammatical rules (agreement, modals, articles, redundancy)
            foreach (Match m in Regex.Matches(text, @"\b(he|she|it)\s+don't\b", RegexOptions.IgnoreCase))
                issues.Add(new LocalIssue { Category = "Correctness", Message = "Use 'doesn't' with '" + m.Groups[1].Value + "'.", Offset = m.Index, Length = m.Length, Original = m.Value, Replacement = m.Groups[1].Value + " doesn't" });
            foreach (Match m in Regex.Matches(text, @"\b(I|you|we|they)\s+doesn't\b", RegexOptions.IgnoreCase))
                issues.Add(new LocalIssue { Category = "Correctness", Message = "Use 'don't' with '" + m.Groups[1].Value + "'.", Offset = m.Index, Length = m.Length, Original = m.Value, Replacement = m.Groups[1].Value + " don't" });
            foreach (Match m in Regex.Matches(text, @"\b(could|should|would)\s+of\b", RegexOptions.IgnoreCase))
                issues.Add(new LocalIssue { Category = "Correctness", Message = "Use '" + m.Groups[1].Value + " have'.", Offset = m.Index, Length = m.Length, Original = m.Value, Replacement = m.Groups[1].Value + " have" });
            foreach (Match m in Regex.Matches(text, @"\bmore\s+(better|faster|easier|harder|cheaper|simpler|stronger)\b", RegexOptions.IgnoreCase))
                issues.Add(new LocalIssue { Category = "Correctness", Message = "Avoid double comparative: use '" + m.Groups[1].Value + "'.", Offset = m.Index, Length = m.Length, Original = m.Value, Replacement = m.Groups[1].Value });
            foreach (Match m in Regex.Matches(text, @"\b(revert|return|reply)\s+back\b", RegexOptions.IgnoreCase))
                issues.Add(new LocalIssue { Category = "Clarity", Message = "Redundant 'back': use '" + m.Groups[1].Value + "'.", Offset = m.Index, Length = m.Length, Original = m.Value, Replacement = m.Groups[1].Value });
            foreach (Match m in Regex.Matches(text, @"\bdiscuss\s+about\b", RegexOptions.IgnoreCase))
                issues.Add(new LocalIssue { Category = "Clarity", Message = "Use 'discuss' without 'about'.", Offset = m.Index, Length = m.Length, Original = m.Value, Replacement = char.IsUpper(m.Value[0]) ? "Discuss" : "discuss" });
            foreach (Match m in Regex.Matches(text, @"\b(we|they|you)\s+tiring\b", RegexOptions.IgnoreCase))
                issues.Add(new LocalIssue { Category = "Correctness", Message = "Did you mean '" + m.Groups[1].Value + " are trying'?", Offset = m.Index, Length = m.Length, Original = m.Value, Replacement = m.Groups[1].Value + " are trying" });
            foreach (Match m in Regex.Matches(text, @"\b([aA])\s+([aeiouAEIOU][a-zA-Z]{2,})\b"))
            {
                string w2 = m.Groups[2].Value.ToLower();
                if (!w2.StartsWith("uni") && !w2.StartsWith("use") && !w2.StartsWith("one"))
                    issues.Add(new LocalIssue { Category = "Correctness", Message = "Use 'an' before vowel sound.", Offset = m.Index, Length = m.Length, Original = m.Value, Replacement = (m.Groups[1].Value == "A" ? "An " : "an ") + m.Groups[2].Value });
            }

            // 3. Clarity / Phrase rules
            foreach (var rule in PhraseRules)
            {
                foreach (Match m in Regex.Matches(text, rule.Key, RegexOptions.IgnoreCase))
                {
                    string rep = char.IsUpper(m.Value[0])
                        ? char.ToUpper(rule.Value[0]) + rule.Value.Substring(1)
                        : rule.Value;
                    issues.Add(new LocalIssue
                    {
                        Category = "Clarity",
                        Message = "More concise: '" + rep + "'",
                        Offset = m.Index,
                        Length = m.Length,
                        Original = m.Value,
                        Replacement = rep
                    });
                }
            }

            // 4. Standalone lowercase 'i'
            foreach (Match m in Regex.Matches(text, @"(?<=^|\s)i(?=\s|['’]|$|[.,!?])"))
            {
                issues.Add(new LocalIssue
                {
                    Category = "Correctness",
                    Message = "Capitalize pronoun 'I'.",
                    Offset = m.Index,
                    Length = m.Length,
                    Original = m.Value,
                    Replacement = "I"
                });
            }

            // 5. Repeated adjacent words ("the the")
            foreach (Match m in Regex.Matches(text, @"\b([a-zA-Z]{2,})\s+\1\b", RegexOptions.IgnoreCase))
            {
                issues.Add(new LocalIssue
                {
                    Category = "Correctness",
                    Message = "Repeated word '" + m.Groups[1].Value + "'.",
                    Offset = m.Index,
                    Length = m.Length,
                    Original = m.Value,
                    Replacement = m.Groups[1].Value
                });
            }

            // 5b. Double spaces ("it  didn't" -> "it didn't")
            foreach (Match m in Regex.Matches(text, @"(?<=\S) {2,}(?=\S)"))
            {
                issues.Add(new LocalIssue
                {
                    Category = "Correctness",
                    Message = "Extra space.",
                    Offset = m.Index,
                    Length = m.Length,
                    Original = m.Value,
                    Replacement = " "
                });
            }

            // 5c. Missing 'what' in "that was I/we/they..." -> "that was what I..."
            foreach (Match m in Regex.Matches(text, @"\b(that\s+was)\s+(I|we|they|he|she|you)\b", RegexOptions.IgnoreCase))
            {
                string rep = m.Groups[1].Value + " what " + m.Groups[2].Value;
                issues.Add(new LocalIssue
                {
                    Category = "Correctness",
                    Message = "Missing word: '" + rep + "'.",
                    Offset = m.Index,
                    Length = m.Length,
                    Original = m.Value,
                    Replacement = rep
                });
            }

            // 5d. Run-on clause before "I know / I need / We need"
            foreach (Match m in Regex.Matches(text, @"\b([a-z]{3,})\s+(I\s+(?:know|need|want|think)|We\s+(?:need|have|haven't))\b"))
            {
                string rep = m.Groups[1].Value + ". " + m.Groups[2].Value;
                if (!Overlaps(issues, m.Index, m.Length))
                {
                    issues.Add(new LocalIssue
                    {
                        Category = "Clarity",
                        Message = "Run-on sentence: split with a period ('" + rep + "').",
                        Offset = m.Index,
                        Length = m.Length,
                        Original = m.Value,
                        Replacement = rep
                    });
                }
            }

            // 5e. Missing comma before coordinating 'but' / 'so' between clauses
            foreach (Match m in Regex.Matches(text, @"(?<=\b[a-zA-Z]+\s+)([a-zA-Z]+)\s+(but|so)\b(?=\s+[a-zA-Z])"))
            {
                string w1 = m.Groups[1].Value;
                string conj = m.Groups[2].Value;
                if (w1.Equals("not", StringComparison.OrdinalIgnoreCase) || w1.Equals("is", StringComparison.OrdinalIgnoreCase)) continue;
                string rep = w1 + ", " + conj;
                if (!Overlaps(issues, m.Index, m.Length))
                {
                    issues.Add(new LocalIssue
                    {
                        Category = "Correctness",
                        Message = "Add comma before '" + conj + "': '" + rep + "'.",
                        Offset = m.Index,
                        Length = m.Length,
                        Original = m.Value,
                        Replacement = rep
                    });
                }
            }

            // 6. Common typos & missing apostrophes
            foreach (Match m in Regex.Matches(text, @"\b[a-zA-Z]{2,}\b"))
            {
                string rep;
                if (TypoMap.TryGetValue(m.Value, out rep))
                {
                    if (char.IsUpper(m.Value[0]) && char.IsLower(rep[0]))
                    {
                        rep = char.ToUpper(rep[0]) + rep.Substring(1);
                    }
                    if (!Overlaps(issues, m.Index, m.Length))
                    {
                        issues.Add(new LocalIssue
                        {
                            Category = "Spelling",
                            Message = "Spelling: '" + m.Value + "' → '" + rep + "'",
                            Offset = m.Index,
                            Length = m.Length,
                            Original = m.Value,
                            Replacement = rep
                        });
                    }
                }
            }

            // 6b. Personal & Cloud-learned rules (<1ms offline)
            foreach (var kv in LearnedRuleStore.GetSnapshot())
            {
                foreach (Match m in Regex.Matches(text, @"\b" + Regex.Escape(kv.Key) + @"\b", RegexOptions.IgnoreCase))
                {
                    if (!Overlaps(issues, m.Index, m.Length))
                    {
                        string rep = kv.Value;
                        if (char.IsUpper(m.Value[0]) && char.IsLower(rep[0]))
                            rep = char.ToUpper(rep[0]) + rep.Substring(1);
                        issues.Add(new LocalIssue
                        {
                            Category = "Learned",
                            Message = "Remembered fix: '" + m.Value + "' → '" + rep + "'",
                            Offset = m.Index,
                            Length = m.Length,
                            Original = m.Value,
                            Replacement = rep
                        });
                    }
                }
            }

            // 7. Full Windows built-in English dictionary spellchecker (100k+ words, <5ms)
            try
            {
                EnsureSpellBox();
                _spellBox.Text = text;
                int idx = _spellBox.GetNextSpellingErrorCharacterIndex(0, System.Windows.Documents.LogicalDirection.Forward);
                int guard = 0;
                while (idx >= 0 && guard++ < 40)
                {
                    int len = _spellBox.GetSpellingErrorLength(idx);
                    if (len <= 0 || idx + len > text.Length) break;
                    string word = text.Substring(idx, len);
                    if (!TechWhitelist.Contains(word) && !LearnedRuleStore.IsIgnored(word) && !Overlaps(issues, idx, len))
                    {
                        var err = _spellBox.GetSpellingError(idx);
                        string best = null;
                        if (err != null)
                        {
                            foreach (string s in err.Suggestions) { best = s; break; }
                        }
                        if (!string.IsNullOrEmpty(best))
                        {
                            issues.Add(new LocalIssue
                            {
                                Category = "Spelling",
                                Message = "Spelling: '" + word + "' → '" + best + "'",
                                Offset = idx,
                                Length = len,
                                Original = word,
                                Replacement = best
                            });
                        }
                    }
                    idx = _spellBox.GetNextSpellingErrorCharacterIndex(idx + len, System.Windows.Documents.LogicalDirection.Forward);
                }
            }
            catch { }

            issues.Sort((a, b) => a.Offset.CompareTo(b.Offset));
            return issues;
        }

        private static bool Overlaps(List<LocalIssue> existing, int start, int len)
        {
            int end = start + len;
            foreach (var iss in existing)
            {
                int es = iss.Offset;
                int ee = es + iss.Length;
                if (!(end <= es || start >= ee)) return true;
            }
            return false;
        }

        public static string ApplyAll(string text, List<LocalIssue> issues)
        {
            string updated = text;
            int lastStart = int.MaxValue;
            var sorted = new List<LocalIssue>(issues);
            sorted.Sort((a, b) => b.Offset.CompareTo(a.Offset));
            foreach (var iss in sorted)
            {
                int s = iss.Offset;
                int e = s + iss.Length;
                if (s >= 0 && e <= updated.Length && e <= lastStart)
                {
                    updated = updated.Substring(0, s) + iss.Replacement + updated.Substring(e);
                    lastStart = s;
                }
            }
            return updated;
        }
    }

    public class FloatingPillForm : Form
    {
        private const int WS_EX_NOACTIVATE = 0x08000000;
        private const int WS_EX_TOOLWINDOW = 0x00000080;
        private readonly System.Windows.Forms.Timer _animTimer;
        private float _angle = 0f;
        private int _issueCount = 0;
        private bool _checking = false;

        public event Action PillClicked;

        public FloatingPillForm()
        {
            FormBorderStyle = FormBorderStyle.None;
            StartPosition = FormStartPosition.Manual;
            ShowInTaskbar = false;
            TopMost = true;
            Width = 72;
            Height = 32;
            BackColor = Color.White;
            DoubleBuffered = true;
            Cursor = Cursors.Hand;

            var path = new System.Drawing.Drawing2D.GraphicsPath();
            int r = 15;
            path.AddArc(0, 0, r * 2, r * 2, 180, 90);
            path.AddArc(Width - r * 2, 0, r * 2, r * 2, 270, 90);
            path.AddArc(Width - r * 2, Height - r * 2, r * 2, r * 2, 0, 90);
            path.AddArc(0, Height - r * 2, r * 2, r * 2, 90, 90);
            path.CloseFigure();
            Region = new Region(path);

            _animTimer = new System.Windows.Forms.Timer { Interval = 45 };
            _animTimer.Tick += (s, e) => { _angle = (_angle + 16f) % 360f; Invalidate(); };
            Click += (s, e) => { if (PillClicked != null) PillClicked(); };
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            base.OnPaint(e);
            e.Graphics.SmoothingMode = System.Drawing.Drawing2D.SmoothingMode.AntiAlias;
            var accent = _issueCount > 0 ? Color.FromArgb(244, 63, 94) : Color.FromArgb(16, 185, 129);
            using (var dotBrush = new SolidBrush(accent))
                e.Graphics.FillEllipse(dotBrush, 5, 5, 22, 22);

            if (_checking || _issueCount > 0)
            {
                var ringColor = _checking ? Color.FromArgb(56, 189, 248) : Color.FromArgb(253, 164, 175);
                using (var ringPen = new Pen(ringColor, 2.2f))
                    e.Graphics.DrawArc(ringPen, 3, 3, 26, 26, _angle, 115);
            }

            using (var wfFont = new Font("Segoe UI", 9f, FontStyle.Bold))
            using (var whiteBrush = new SolidBrush(Color.White))
            using (var txtBrush = new SolidBrush(Color.FromArgb(15, 23, 42)))
            {
                var sf = new StringFormat { Alignment = StringAlignment.Center, LineAlignment = StringAlignment.Center };
                e.Graphics.DrawString("W", wfFont, whiteBrush, new RectangleF(5, 5, 22, 22), sf);
                string label = _checking ? "..." : (_issueCount > 0 ? _issueCount.ToString() : "✓");
                e.Graphics.DrawString(label, wfFont, txtBrush, new RectangleF(29, 4, 38, 24), sf);
            }
        }

        protected override CreateParams CreateParams
        {
            get
            {
                CreateParams cp = base.CreateParams;
                cp.ExStyle |= WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW;
                return cp;
            }
        }

        protected override bool ShowWithoutActivation { get { return true; } }

        public void UpdateBadge(int issueCount, Rectangle anchorRect)
        {
            _issueCount = issueCount;
            _checking = false;
            if (_issueCount > 0) _animTimer.Start();
            else _animTimer.Stop();
            Invalidate();

            Rectangle screen = Screen.FromRectangle(anchorRect).WorkingArea;
            int x = Math.Min(screen.Right - Width - 6, Math.Max(screen.Left + 6, anchorRect.Right - Width - 8));
            int y = Math.Min(screen.Bottom - Height - 6, Math.Max(screen.Top + 6, anchorRect.Bottom - Height - 6));
            Location = new Point(x, y);
            if (!Visible) Show();
        }
    }

    public class InlineUnderlineOverlayForm : Form
    {
        private const int WS_EX_NOACTIVATE = 0x08000000;
        private const int WS_EX_TOOLWINDOW = 0x00000080;
        private const int WS_EX_TRANSPARENT = 0x00000020;
        private const int WS_EX_LAYERED = 0x00080000;
        private const int ULW_ALPHA = 0x02;
        private const byte AC_SRC_OVER = 0x00;
        private const byte AC_SRC_ALPHA = 0x01;
        private const int WM_NCHITTEST = 0x0084;
        private const int HTTRANSPARENT = -1;

        [StructLayout(LayoutKind.Sequential)]
        private struct WIN32_POINT { public int x, y; }

        [StructLayout(LayoutKind.Sequential)]
        private struct WIN32_SIZE { public int cx, cy; }

        [StructLayout(LayoutKind.Sequential, Pack = 1)]
        private struct BLENDFUNCTION
        {
            public byte BlendOp;
            public byte BlendFlags;
            public byte SourceConstantAlpha;
            public byte AlphaFormat;
        }

        [DllImport("user32.dll", SetLastError = true)]
        private static extern bool UpdateLayeredWindow(
            IntPtr hwnd,
            IntPtr hdcDst,
            ref WIN32_POINT pptDst,
            ref WIN32_SIZE psize,
            IntPtr hdcSrc,
            ref WIN32_POINT pptSrc,
            int crKey,
            ref BLENDFUNCTION pblend,
            int dwFlags);

        [DllImport("user32.dll")]
        private static extern IntPtr GetDC(IntPtr hWnd);

        [DllImport("user32.dll")]
        private static extern int ReleaseDC(IntPtr hWnd, IntPtr hDC);

        [DllImport("gdi32.dll")]
        private static extern IntPtr CreateCompatibleDC(IntPtr hDC);

        [DllImport("gdi32.dll")]
        private static extern bool DeleteDC(IntPtr hDC);

        [DllImport("gdi32.dll")]
        private static extern IntPtr SelectObject(IntPtr hDC, IntPtr hObject);

        [DllImport("gdi32.dll")]
        private static extern bool DeleteObject(IntPtr hObject);

        private string _lastRenderKey = "";

        public InlineUnderlineOverlayForm()
        {
            FormBorderStyle = FormBorderStyle.None;
            StartPosition = FormStartPosition.Manual;
            ShowInTaskbar = false;
            TopMost = true;
            Width = 1;
            Height = 1;
        }

        protected override CreateParams CreateParams
        {
            get
            {
                CreateParams cp = base.CreateParams;
                cp.ExStyle |= WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW | WS_EX_TRANSPARENT | WS_EX_LAYERED;
                return cp;
            }
        }

        protected override bool ShowWithoutActivation { get { return true; } }

        protected override void WndProc(ref Message m)
        {
            if (m.Msg == WM_NCHITTEST)
            {
                m.Result = (IntPtr)HTTRANSPARENT;
                return;
            }
            base.WndProc(ref m);
        }

        public void HideOverlay()
        {
            _lastRenderKey = "";
            if (Visible) Hide();
        }

        private static Color ColorForCategory(string category)
        {
            if (string.Equals(category, "Spelling", StringComparison.OrdinalIgnoreCase))
                return Color.FromArgb(235, 244, 63, 94);
            if (string.Equals(category, "Clarity", StringComparison.OrdinalIgnoreCase))
                return Color.FromArgb(235, 139, 92, 246);
            if (string.Equals(category, "Learned", StringComparison.OrdinalIgnoreCase))
                return Color.FromArgb(235, 16, 185, 129);
            return Color.FromArgb(235, 59, 130, 246);
        }

        public void UpdateUnderlines(Rectangle containerBounds, List<UnderlineSpan> spans)
        {
            if (spans == null || spans.Count == 0 || containerBounds.Width < 12 || containerBounds.Height < 12)
            {
                HideOverlay();
                return;
            }

            var sb = new StringBuilder();
            sb.Append(containerBounds.Left).Append(',').Append(containerBounds.Top).Append(',')
              .Append(containerBounds.Width).Append(',').Append(containerBounds.Height).Append('|');
            foreach (var sp in spans)
            {
                sb.Append(sp.Bounds.Left).Append(',').Append(sp.Bounds.Top).Append(',')
                  .Append(sp.Bounds.Width).Append(',').Append(sp.Bounds.Height).Append(':')
                  .Append(sp.Category).Append(';');
            }
            string renderKey = sb.ToString();
            if (renderKey == _lastRenderKey && Visible) return;
            _lastRenderKey = renderKey;

            Location = new Point(containerBounds.Left, containerBounds.Top);
            Size = new Size(containerBounds.Width, containerBounds.Height);
            if (!Visible) Show();

            using (var bmp = new Bitmap(containerBounds.Width, containerBounds.Height, PixelFormat.Format32bppArgb))
            {
                using (var g = Graphics.FromImage(bmp))
                {
                    g.Clear(Color.Transparent);
                    g.SmoothingMode = SmoothingMode.AntiAlias;
                    foreach (var sp in spans)
                    {
                        int x1 = Math.Max(0, sp.Bounds.Left - containerBounds.Left);
                        int x2 = Math.Min(containerBounds.Width, sp.Bounds.Right - containerBounds.Left);
                        if (x2 - x1 < 4) continue;
                        int yBase = Math.Min(containerBounds.Height - 3, Math.Max(3, sp.Bounds.Bottom - containerBounds.Top - 1));
                        DrawSquiggle(g, x1, x2, yBase, ColorForCategory(sp.Category));
                    }
                }
                ApplyBitmap(bmp, containerBounds.Left, containerBounds.Top);
            }
        }

        private static void DrawSquiggle(Graphics g, int x1, int x2, int yBase, Color color)
        {
            var pts = new List<PointF>();
            int step = 3;
            bool up = true;
            for (int x = x1; x <= x2; x += step)
            {
                pts.Add(new PointF(x, yBase + (up ? -1.4f : 1.2f)));
                up = !up;
            }
            if (pts.Count < 2)
            {
                pts.Add(new PointF(x2, yBase));
            }
            using (var pen = new Pen(color, 1.6f))
            {
                pen.StartCap = LineCap.Round;
                pen.EndCap = LineCap.Round;
                pen.LineJoin = LineJoin.Round;
                g.DrawLines(pen, pts.ToArray());
            }
        }

        private void ApplyBitmap(Bitmap bmp, int left, int top)
        {
            IntPtr screenDc = IntPtr.Zero;
            IntPtr memDc = IntPtr.Zero;
            IntPtr hBitmap = IntPtr.Zero;
            IntPtr oldBitmap = IntPtr.Zero;
            try
            {
                screenDc = GetDC(IntPtr.Zero);
                memDc = CreateCompatibleDC(screenDc);
                hBitmap = bmp.GetHbitmap(Color.FromArgb(0));
                oldBitmap = SelectObject(memDc, hBitmap);

                var size = new WIN32_SIZE { cx = bmp.Width, cy = bmp.Height };
                var topPos = new WIN32_POINT { x = left, y = top };
                var srcPos = new WIN32_POINT { x = 0, y = 0 };
                var blend = new BLENDFUNCTION
                {
                    BlendOp = AC_SRC_OVER,
                    BlendFlags = 0,
                    SourceConstantAlpha = 255,
                    AlphaFormat = AC_SRC_ALPHA
                };
                UpdateLayeredWindow(Handle, screenDc, ref topPos, ref size, memDc, ref srcPos, 0, ref blend, ULW_ALPHA);
            }
            finally
            {
                if (oldBitmap != IntPtr.Zero && memDc != IntPtr.Zero) SelectObject(memDc, oldBitmap);
                if (hBitmap != IntPtr.Zero) DeleteObject(hBitmap);
                if (memDc != IntPtr.Zero) DeleteDC(memDc);
                if (screenDc != IntPtr.Zero) ReleaseDC(IntPtr.Zero, screenDc);
            }
        }
    }

    public class HotkeyWindow : NativeWindow, IDisposable
    {
        public const int WM_HOTKEY = 0x0312;
        public event Action HotkeyPressed;
        public HotkeyWindow() { CreateHandle(new CreateParams()); }
        protected override void WndProc(ref Message m)
        {
            if (m.Msg == WM_HOTKEY && HotkeyPressed != null) HotkeyPressed();
            base.WndProc(ref m);
        }
        public void Dispose() { DestroyHandle(); }
    }

    public sealed class AnimatedBrandMark : Control
    {
        private readonly System.Windows.Forms.Timer _timer;
        private float _angle;
        private bool _active;

        public AnimatedBrandMark()
        {
            Size = new Size(28, 28);
            AccessibleName = "WriteFlow AI";
            AccessibleRole = AccessibleRole.Graphic;
            SetStyle(ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.UserPaint, true);
            _timer = new System.Windows.Forms.Timer { Interval = 40 };
            _timer.Tick += (s, e) =>
            {
                _angle += 0.16f;
                if (_angle >= Math.PI * 2) _angle -= (float)(Math.PI * 2);
                Invalidate();
            };
        }

        public void Start()
        {
            _active = true;
            AccessibleDescription = "WriteFlow is generating a rewrite";
            _timer.Start();
            Invalidate();
        }

        public void Stop()
        {
            _active = false;
            AccessibleDescription = "WriteFlow is ready";
            _timer.Stop();
            Invalidate();
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            base.OnPaint(e);
            e.Graphics.SmoothingMode = SmoothingMode.AntiAlias;
            int side = Math.Min(Width, Height) - 4;
            if (side <= 0) return;
            var bounds = new Rectangle((Width - side) / 2, (Height - side) / 2, side, side);
            using (var background = new SolidBrush(Color.FromArgb(16, 185, 129)))
                e.Graphics.FillRectangle(background, bounds);
            using (var font = new Font("Segoe UI", 13, FontStyle.Bold, GraphicsUnit.Pixel))
            using (var foreground = new SolidBrush(Color.FromArgb(2, 6, 23)))
            using (var format = new StringFormat { Alignment = StringAlignment.Center, LineAlignment = StringAlignment.Center })
                e.Graphics.DrawString("W", font, foreground, bounds, format);

            if (_active)
            {
                float radius = side * 0.43f;
                float centerX = bounds.Left + bounds.Width / 2f;
                float centerY = bounds.Top + bounds.Height / 2f;
                float dotX = centerX + (float)Math.Cos(_angle) * radius;
                float dotY = centerY + (float)Math.Sin(_angle) * radius;
                using (var orbit = new SolidBrush(Color.White))
                    e.Graphics.FillEllipse(orbit, dotX - 2.5f, dotY - 2.5f, 5, 5);
            }
        }

        protected override void Dispose(bool disposing)
        {
            if (disposing) _timer.Dispose();
            base.Dispose(disposing);
        }
    }

    public class TrayAppContext : ApplicationContext
    {
        private const string CloudApiBase = "https://writeflow.141.148.222.24.sslip.io/api/v1";
        private const string LocalApiBase = "http://127.0.0.1:8001/api/v1";
        private const string CloudWebBase = "https://writeflow.141.148.222.24.sslip.io";
        private const string LocalWebBase = "http://127.0.0.1:8001";
        private const string RunKeyPath = @"Software\Microsoft\Windows\CurrentVersion\Run";
        private const string RunAppName = "WriteFlowAI";
        private const int HOTKEY_ID = 9001;
        private const uint MOD_CONTROL = 0x0002;
        private const uint MOD_SHIFT = 0x0004;
        private const uint VK_G = 0x47;
        private const uint VK_W = 0x57;

        [StructLayout(LayoutKind.Sequential)]
        private struct RECT { public int Left, Top, Right, Bottom; }

        [StructLayout(LayoutKind.Sequential)]
        private struct POINT { public int X, Y; }

        [StructLayout(LayoutKind.Sequential)]
        private struct GUITHREADINFO
        {
            public int cbSize;
            public int flags;
            public IntPtr hwndActive;
            public IntPtr hwndFocus;
            public IntPtr hwndCapture;
            public IntPtr hwndMenuOwner;
            public IntPtr hwndMoveSize;
            public IntPtr hwndCaret;
            public RECT rcCaret;
        }

        private const int EM_POSFROMCHAR = 0x00D6;

        [DllImport("user32.dll")]
        private static extern bool RegisterHotKey(IntPtr hWnd, int id, uint fsModifiers, uint vk);
        [DllImport("user32.dll")]
        private static extern bool UnregisterHotKey(IntPtr hWnd, int id);
        [DllImport("user32.dll")]
        private static extern IntPtr GetForegroundWindow();
        [DllImport("user32.dll")]
        private static extern bool SetForegroundWindow(IntPtr hWnd);
        [DllImport("user32.dll")]
        private static extern uint GetWindowThreadProcessId(IntPtr hWnd, out uint processId);
        [DllImport("user32.dll")]
        private static extern bool GetGUIThreadInfo(uint idThread, ref GUITHREADINFO lpgui);
        [DllImport("user32.dll")]
        private static extern bool ClientToScreen(IntPtr hWnd, ref POINT lpPoint);
        [DllImport("user32.dll", CharSet = CharSet.Auto)]
        private static extern IntPtr SendMessage(IntPtr hWnd, int Msg, IntPtr wParam, IntPtr lParam);
        [DllImport("user32.dll", CharSet = CharSet.Auto)]
        private static extern int GetClassName(IntPtr hWnd, StringBuilder lpClassName, int nMaxCount);

        private readonly NotifyIcon _trayIcon;
        private readonly HotkeyWindow _hotkeyWindow;
        private readonly FloatingPillForm _pill;
        private readonly InlineUnderlineOverlayForm _underlineOverlay;
        private readonly System.Windows.Forms.Timer _watchTimer;
        private readonly System.Windows.Forms.Timer _precomputeTimer;
        private readonly string _tokenPath;
        private readonly string _backendModePath;
        private string _token;
        private string _mode = "fluent";
        private string _lang = "en-US";
        private bool _autoWatch = true;
        private bool _inlineUnderlines = true;
        private bool _useLocalBackend = false;

        private AutomationElement _lastTargetEl;
        private IntPtr _lastTargetHwnd = IntPtr.Zero;
        private string _lastText = "";
        private List<LocalIssue> _lastIssues = new List<LocalIssue>();
        private Rectangle _lastRect = Rectangle.Empty;
        private string _undoText = null;
        private AutomationElement _undoEl = null;
        private IntPtr _undoHwnd = IntPtr.Zero;
        private readonly object _aiCacheLock = new object();
        private readonly Dictionary<string, string> _aiCache = new Dictionary<string, string>();
        private string _aiInFlightKey = null;
        private bool _popupOpen = false;
        private readonly JavaScriptSerializer _json = new JavaScriptSerializer();

        private string ActiveApiBase { get { return _useLocalBackend ? LocalApiBase : CloudApiBase; } }
        private string ActiveWebBase { get { return _useLocalBackend ? LocalWebBase : CloudWebBase; } }

        public TrayAppContext()
        {
            string appDir = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData), "WriteFlow");
            Directory.CreateDirectory(appDir);
            _tokenPath = Path.Combine(appDir, "token.txt");
            _backendModePath = Path.Combine(appDir, "backend_mode.txt");
            if (File.Exists(_tokenPath)) _token = File.ReadAllText(_tokenPath).Trim();
            if (File.Exists(_backendModePath)) _useLocalBackend = File.ReadAllText(_backendModePath).Trim() == "local";

            LearnedRuleStore.Init(appDir);
            LearnedRuleStore.SyncCloudRulesAsync(ActiveApiBase);
            LearnedRuleStore.SyncPreferencesAsync(ActiveApiBase, _token);
            EnsureLocalCoeditServerAsync();
            EnsureAutoStart(true);

            _trayIcon = new NotifyIcon
            {
                Icon = SystemIcons.Application,
                Text = "WriteFlow AI (24/7 Offline + Auto-Suggest)",
                Visible = true,
                ContextMenuStrip = BuildMenu()
            };

            _pill = new FloatingPillForm();
            _pill.PillClicked += OnPillClicked;
            _underlineOverlay = new InlineUnderlineOverlayForm();

            _watchTimer = new System.Windows.Forms.Timer { Interval = 350 };
            _watchTimer.Tick += OnWatchTick;
            _watchTimer.Start();

            _precomputeTimer = new System.Windows.Forms.Timer { Interval = 900 };
            _precomputeTimer.Tick += (s, e) =>
            {
                _precomputeTimer.Stop();
                PrecomputeAiRewriteAsync(_lastText, _lastIssues, _mode);
            };

            _hotkeyWindow = new HotkeyWindow();
            _hotkeyWindow.HotkeyPressed += OnHotkeyPressed;
            if (!RegisterHotKey(_hotkeyWindow.Handle, HOTKEY_ID, MOD_CONTROL | MOD_SHIFT, VK_G))
            {
                RegisterHotKey(_hotkeyWindow.Handle, HOTKEY_ID, MOD_CONTROL | MOD_SHIFT, VK_W);
            }

            _trayIcon.ShowBalloonTip(2500, "WriteFlow AI (24/7)", "Offline auto-suggestions active. Just type in any app — no shortcuts needed!", ToolTipIcon.Info);
        }

        private bool IsAutoStartEnabled()
        {
            try
            {
                using (var key = Registry.CurrentUser.OpenSubKey(RunKeyPath, false))
                {
                    return key != null && key.GetValue(RunAppName) != null;
                }
            }
            catch { return false; }
        }

        private void EnsureAutoStart(bool enable)
        {
            try
            {
                using (var key = Registry.CurrentUser.OpenSubKey(RunKeyPath, true))
                {
                    if (key == null) return;
                    if (enable) key.SetValue(RunAppName, "\"" + Application.ExecutablePath + "\"");
                    else key.DeleteValue(RunAppName, false);
                }
            }
            catch { }
        }

        private ContextMenuStrip BuildMenu()
        {
            var menu = new ContextMenuStrip();

            var autoWatchItem = new ToolStripMenuItem("Auto-Suggest While Typing (No Shortcut)") { Checked = _autoWatch };
            autoWatchItem.Click += (s, e) =>
            {
                _autoWatch = !_autoWatch;
                autoWatchItem.Checked = _autoWatch;
                if (!_autoWatch) HideOverlays();
            };
            menu.Items.Add(autoWatchItem);

            var underlineItem = new ToolStripMenuItem("Show Inline Underlines (OS-Wide)") { Checked = _inlineUnderlines };
            underlineItem.Click += (s, e) =>
            {
                _inlineUnderlines = !_inlineUnderlines;
                underlineItem.Checked = _inlineUnderlines;
                if (!_inlineUnderlines) _underlineOverlay.HideOverlay();
            };
            menu.Items.Add(underlineItem);

            var startupItem = new ToolStripMenuItem("Run 24/7 on Windows Startup") { Checked = IsAutoStartEnabled() };
            startupItem.Click += (s, e) =>
            {
                bool next = !IsAutoStartEnabled();
                EnsureAutoStart(next);
                startupItem.Checked = next;
            };
            menu.Items.Add(startupItem);

            menu.Items.Add("Check Selected Text Now", null, (s, e) => OnHotkeyPressed());
            menu.Items.Add("Undo Last Fix", null, (s, e) => PerformUndo());

            var modeMenu = new ToolStripMenuItem("AI Style");
            foreach (string m in new[] { "fluent", "professional", "concise", "executive", "casual", "academic" })
            {
                string modeCopy = m;
                var item = new ToolStripMenuItem(modeCopy) { Checked = (_mode == modeCopy) };
                item.Click += (s, e) =>
                {
                    _mode = modeCopy;
                    foreach (ToolStripMenuItem sub in modeMenu.DropDownItems) sub.Checked = (sub.Text == _mode);
                };
                modeMenu.DropDownItems.Add(item);
            }
            menu.Items.Add(modeMenu);

            var langMenu = new ToolStripMenuItem("Dialect");
            foreach (string l in new[] { "en-US", "en-GB" })
            {
                string langCopy = l;
                var item = new ToolStripMenuItem(langCopy) { Checked = (_lang == langCopy) };
                item.Click += (s, e) =>
                {
                    _lang = langCopy;
                    foreach (ToolStripMenuItem sub in langMenu.DropDownItems) sub.Checked = (sub.Text == _lang);
                };
                langMenu.DropDownItems.Add(item);
            }
            menu.Items.Add(langMenu);

            var localBackendItem = new ToolStripMenuItem("Use Local Server (127.0.0.1:8001)") { Checked = _useLocalBackend };
            localBackendItem.Click += (s, e) =>
            {
                _useLocalBackend = !_useLocalBackend;
                localBackendItem.Checked = _useLocalBackend;
                try { File.WriteAllText(_backendModePath, _useLocalBackend ? "local" : "cloud"); } catch { }
                LearnedRuleStore.SyncCloudRulesAsync(ActiveApiBase);
                LearnedRuleStore.SyncPreferencesAsync(ActiveApiBase, _token);
            };
            menu.Items.Add(localBackendItem);

            menu.Items.Add("Word Preferences & Dictionary...", null, (s, e) => ShowWordPreferencesDialog());
            menu.Items.Add("Sign In (for Cloud AI Rewrite)...", null, (s, e) => ShowLoginDialog());
            menu.Items.Add("Open Web Editor...", null, (s, e) =>
            {
                try { Process.Start(new ProcessStartInfo { FileName = ActiveWebBase + "/", UseShellExecute = true }); }
                catch (Exception ex) { MessageBox.Show("Could not open Web Editor: " + ex.Message, "WriteFlow AI", MessageBoxButtons.OK, MessageBoxIcon.Warning); }
            });
            menu.Items.Add("Open Icon Studio...", null, (s, e) =>
            {
                try
                {
                    Process.Start(new ProcessStartInfo { FileName = ActiveWebBase + "/icon-studio.html", UseShellExecute = true });
                }
                catch (Exception ex)
                {
                    MessageBox.Show("Could not open Icon Studio: " + ex.Message, "WriteFlow AI", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                }
            });
            menu.Items.Add(new ToolStripSeparator());
            menu.Items.Add("Exit", null, (s, e) => ExitApp());
            return menu;
        }

        private void HideOverlays()
        {
            _pill.Hide();
            _underlineOverlay.HideOverlay();
        }

        private void OnWatchTick(object sender, EventArgs e)
        {
            if (!_autoWatch || _popupOpen)
            {
                _underlineOverlay.HideOverlay();
                return;
            }
            try
            {
                var el = AutomationElement.FocusedElement;
                if (el == null) { HideOverlays(); return; }

                int pid = el.Current.ProcessId;
                if (pid == Process.GetCurrentProcess().Id) return;

                var ct = el.Current.ControlType;
                if (ct != ControlType.Edit && ct != ControlType.Document)
                {
                    HideOverlays();
                    return;
                }

                var rectWin = el.Current.BoundingRectangle;
                if (rectWin.IsEmpty || rectWin.Width < 40 || rectWin.Height < 18)
                {
                    HideOverlays();
                    return;
                }

                string text = ReadElementText(el);
                if (string.IsNullOrWhiteSpace(text) || text.Trim().Length < 4)
                {
                    HideOverlays();
                    return;
                }

                _lastTargetEl = el;
                _lastTargetHwnd = GetForegroundWindow();
                var boxRect = new Rectangle((int)rectWin.Left, (int)rectWin.Top, (int)rectWin.Width, (int)rectWin.Height);
                _lastRect = GetCaretAnchorRect(el, _lastTargetHwnd, boxRect);

                if (text != _lastText)
                {
                    LearnFromManualEdit(_lastText, text, _lastIssues);
                    _lastText = text;
                    _lastIssues = LocalOfflineEngine.Check(text);
                    _precomputeTimer.Stop();
                    if (text.Trim().Length >= 12) _precomputeTimer.Start();
                }

                _pill.UpdateBadge(_lastIssues.Count, _lastRect);
                if (_inlineUnderlines && _lastIssues.Count > 0)
                {
                    var overlayBounds = Rectangle.Intersect(boxRect, Screen.FromRectangle(boxRect).WorkingArea);
                    var spans = ResolveUnderlineSpans(el, _lastTargetHwnd, overlayBounds, _lastText, _lastIssues);
                    _underlineOverlay.UpdateUnderlines(overlayBounds, spans);
                }
                else
                {
                    _underlineOverlay.HideOverlay();
                }
            }
            catch
            {
                HideOverlays();
            }
        }

        private List<UnderlineSpan> ResolveUnderlineSpans(
            AutomationElement el,
            IntPtr hwnd,
            Rectangle boxRect,
            string text,
            List<LocalIssue> issues)
        {
            var spans = new List<UnderlineSpan>();
            if (issues == null || issues.Count == 0 || boxRect.Width < 12 || boxRect.Height < 12)
                return spans;

            int cap = Math.Min(issues.Count, 25);

            // 1. UI Automation TextPattern (Win11 Notepad, Edge, Chrome, Word, VS Code, Electron)
            try
            {
                object tpObj;
                if (el != null && el.TryGetCurrentPattern(TextPattern.Pattern, out tpObj))
                {
                    var tp = tpObj as TextPattern;
                    if (tp != null)
                    {
                        TextPatternRange docRange = tp.DocumentRange;
                        for (int i = 0; i < cap; i++)
                        {
                            var iss = issues[i];
                            if (string.IsNullOrEmpty(iss.Original) || iss.Length <= 0) continue;

                            TextPatternRange matchRange = FindIssueTextRange(docRange, text, iss);
                            if (matchRange == null) continue;

                            var rects = matchRange.GetBoundingRectangles();
                            if (rects == null) continue;
                            foreach (var r in rects)
                            {
                                if (r.IsEmpty || r.Width < 2 || r.Height < 4 || r.Height > 140) continue;
                                var candidate = new Rectangle((int)r.Left, (int)r.Top, (int)Math.Ceiling(r.Width), (int)Math.Ceiling(r.Height));
                                var clipped = Rectangle.Intersect(candidate, boxRect);
                                if (clipped.Width >= 2 && clipped.Height >= 4)
                                {
                                    spans.Add(new UnderlineSpan
                                    {
                                        Bounds = clipped,
                                        Category = iss.Category,
                                        Issue = iss
                                    });
                                }
                            }
                        }
                        return spans;
                    }
                }
            }
            catch { }

            // 2. Classic Win32 EDIT control fallback via EM_POSFROMCHAR
            try
            {
                if (hwnd != IntPtr.Zero)
                {
                    uint dummy;
                    uint tid = GetWindowThreadProcessId(hwnd, out dummy);
                    var gti = new GUITHREADINFO { cbSize = Marshal.SizeOf(typeof(GUITHREADINFO)) };
                    if (GetGUIThreadInfo(tid, ref gti) && gti.hwndFocus != IntPtr.Zero)
                    {
                        var cls = new StringBuilder(64);
                        GetClassName(gti.hwndFocus, cls, cls.Capacity);
                        string clsName = cls.ToString();
                        if (clsName.IndexOf("EDIT", StringComparison.OrdinalIgnoreCase) >= 0)
                        {
                            int lineH = gti.rcCaret.Bottom > gti.rcCaret.Top ? (gti.rcCaret.Bottom - gti.rcCaret.Top) : 18;
                            for (int i = 0; i < cap; i++)
                            {
                                var iss = issues[i];
                                if (iss.Length <= 0) continue;
                                int p1 = SendMessage(gti.hwndFocus, EM_POSFROMCHAR, (IntPtr)iss.Offset, IntPtr.Zero).ToInt32();
                                int p2 = SendMessage(gti.hwndFocus, EM_POSFROMCHAR, (IntPtr)(iss.Offset + iss.Length), IntPtr.Zero).ToInt32();
                                if (p1 == -1 || p2 == -1) continue;
                                var pt1 = new POINT { X = (short)(p1 & 0xFFFF), Y = (short)((p1 >> 16) & 0xFFFF) };
                                var pt2 = new POINT { X = (short)(p2 & 0xFFFF), Y = (short)((p2 >> 16) & 0xFFFF) };
                                if (!ClientToScreen(gti.hwndFocus, ref pt1) || !ClientToScreen(gti.hwndFocus, ref pt2)) continue;
                                if (Math.Abs(pt1.Y - pt2.Y) <= 4 && pt2.X > pt1.X)
                                {
                                    var candidate = new Rectangle(pt1.X, pt1.Y, pt2.X - pt1.X, lineH);
                                    var clipped = Rectangle.Intersect(candidate, boxRect);
                                    if (clipped.Width >= 2 && clipped.Height >= 4)
                                    {
                                        spans.Add(new UnderlineSpan
                                        {
                                            Bounds = clipped,
                                            Category = iss.Category,
                                            Issue = iss
                                        });
                                    }
                                }
                            }
                        }
                    }
                }
            }
            catch { }

            return spans;
        }

        private static TextPatternRange FindIssueTextRange(TextPatternRange docRange, string text, LocalIssue iss)
        {
            if (docRange == null || iss == null || string.IsNullOrEmpty(iss.Original)) return null;

            // Count which occurrence of iss.Original corresponds to iss.Offset so \r\n differences do not shift spans.
            int occurrenceIndex = 0;
            int searchFrom = 0;
            while (searchFrom < iss.Offset)
            {
                int found = text.IndexOf(iss.Original, searchFrom, StringComparison.Ordinal);
                if (found < 0 || found >= iss.Offset) break;
                occurrenceIndex++;
                searchFrom = found + Math.Max(1, iss.Original.Length);
            }

            try
            {
                TextPatternRange cursor = docRange.Clone();
                TextPatternRange match = null;
                for (int n = 0; n <= occurrenceIndex; n++)
                {
                    match = cursor.FindText(iss.Original, false, false);
                    if (match == null) break;
                    if (n < occurrenceIndex)
                    {
                        cursor.MoveEndpointByRange(TextPatternRangeEndpoint.Start, match, TextPatternRangeEndpoint.End);
                    }
                }
                if (match != null) return match;
            }
            catch { }

            // Fallback: character offset move when FindText cannot match (e.g. newline normalization).
            try
            {
                TextPatternRange range = docRange.Clone();
                range.MoveEndpointByUnit(TextPatternRangeEndpoint.End, TextUnit.Document, -1);
                int moved = range.Move(TextUnit.Character, iss.Offset);
                if (moved == iss.Offset)
                {
                    range.MoveEndpointByUnit(TextPatternRangeEndpoint.End, TextUnit.Character, iss.Length);
                    return range;
                }
            }
            catch { }

            return null;
        }

        private Rectangle GetCaretAnchorRect(AutomationElement el, IntPtr hwnd, Rectangle boxRect)
        {
            // 1. Try UIAutomation TextPattern selection caret (works in Win11 Notepad, Edge, Chrome, Word)
            try
            {
                object tpObj;
                if (el != null && el.TryGetCurrentPattern(TextPattern.Pattern, out tpObj))
                {
                    var tp = tpObj as TextPattern;
                    if (tp != null)
                    {
                        var sel = tp.GetSelection();
                        if (sel != null && sel.Length > 0)
                        {
                            var rects = sel[0].GetBoundingRectangles();
                            if (rects != null && rects.Length > 0)
                            {
                                var r = rects[rects.Length - 1];
                                if (!r.IsEmpty && r.Height > 0 && r.Height < 120)
                                {
                                    return new Rectangle((int)r.Right, (int)r.Top, 74, (int)r.Height + 34);
                                }
                            }
                        }
                    }
                }
            }
            catch { }

            // 2. Try Win32 GUIThreadInfo caret (works in classic Win32 edit controls)
            try
            {
                if (hwnd != IntPtr.Zero)
                {
                    uint dummy;
                    uint tid = GetWindowThreadProcessId(hwnd, out dummy);
                    var gti = new GUITHREADINFO { cbSize = Marshal.SizeOf(typeof(GUITHREADINFO)) };
                    if (GetGUIThreadInfo(tid, ref gti) && gti.hwndCaret != IntPtr.Zero)
                    {
                        var pt = new POINT { X = gti.rcCaret.Right, Y = gti.rcCaret.Bottom };
                        if (ClientToScreen(gti.hwndCaret, ref pt))
                        {
                            return new Rectangle(pt.X + 8, pt.Y + 4, 68, 30);
                        }
                    }
                }
            }
            catch { }

            return boxRect;
        }

        private string ReadElementText(AutomationElement el)
        {
            object vpObj;
            if (el.TryGetCurrentPattern(ValuePattern.Pattern, out vpObj))
            {
                var vp = vpObj as ValuePattern;
                if (vp != null && !string.IsNullOrEmpty(vp.Current.Value)) return vp.Current.Value;
            }
            object tpObj;
            if (el.TryGetCurrentPattern(TextPattern.Pattern, out tpObj))
            {
                var tp = tpObj as TextPattern;
                if (tp != null) return tp.DocumentRange.GetText(5000);
            }
            return "";
        }

        private bool WriteElementText(AutomationElement el, IntPtr hwnd, string newText)
        {
            try
            {
                object vpObj;
                if (el != null && el.TryGetCurrentPattern(ValuePattern.Pattern, out vpObj))
                {
                    var vp = vpObj as ValuePattern;
                    if (vp != null && !vp.Current.IsReadOnly)
                    {
                        vp.SetValue(newText);
                        return true;
                    }
                }
            }
            catch { }

            if (hwnd != IntPtr.Zero)
            {
                string previousClipboard = null;
                try
                {
                    if (Clipboard.ContainsText()) previousClipboard = Clipboard.GetText();
                    Clipboard.SetText(newText);
                    SetForegroundWindow(hwnd);
                    Thread.Sleep(100);
                    SendKeys.SendWait("^a^v");
                    if (!string.IsNullOrEmpty(previousClipboard))
                    {
                        Thread.Sleep(120);
                        Clipboard.SetText(previousClipboard);
                    }
                    return true;
                }
                catch { }
            }
            return false;
        }

        private void PerformUndo()
        {
            if (string.IsNullOrEmpty(_undoText) || _undoHwnd == IntPtr.Zero)
            {
                _trayIcon.ShowBalloonTip(1500, "WriteFlow AI", "Nothing to undo yet.", ToolTipIcon.Info);
                return;
            }
            string restore = _undoText;
            var el = _undoEl;
            var hwnd = _undoHwnd;
            _undoText = null;
            if (WriteElementText(el, hwnd, restore))
            {
                _lastText = restore;
                _lastIssues = LocalOfflineEngine.Check(restore);
                _trayIcon.ShowBalloonTip(1500, "WriteFlow AI", "Restored previous text.", ToolTipIcon.Info);
            }
        }

        private void OnPillClicked()
        {
            if (_popupOpen || string.IsNullOrWhiteSpace(_lastText)) return;
            _popupOpen = true;
            _underlineOverlay.HideOverlay();
            try
            {
                ShowDirectSuggestionsPopup(_lastText, _lastIssues, _lastTargetEl, _lastTargetHwnd);
            }
            finally
            {
                _popupOpen = false;
                if (_lastTargetHwnd != IntPtr.Zero)
                {
                    try { SetForegroundWindow(_lastTargetHwnd); } catch { }
                }
            }
        }

        private void ShowDirectSuggestionsPopup(string text, List<LocalIssue> issues, AutomationElement targetEl, IntPtr targetHwnd)
        {
            var form = new Form
            {
                Text = issues.Count > 0 ? string.Format("WriteFlow AI — {0} suggestion(s)", issues.Count) : "WriteFlow AI — Looking good ✓",
                Width = 540,
                Height = 420,
                StartPosition = FormStartPosition.CenterScreen,
                TopMost = true,
                FormBorderStyle = FormBorderStyle.None,
                MaximizeBox = false,
                BackColor = Color.White,
                ForeColor = Color.FromArgb(15, 23, 42)
            };
            form.Paint += (s, e) =>
            {
                using (var pen = new Pen(Color.FromArgb(203, 213, 225), 2))
                    e.Graphics.DrawRectangle(pen, 1, 1, form.Width - 2, form.Height - 2);
            };

            var header = new Panel
            {
                Dock = DockStyle.Top,
                Height = 46,
                BackColor = Color.FromArgb(248, 250, 252),
                Padding = new Padding(12, 8, 12, 8)
            };
            float animAngle = 0f;
            bool isSpinning = false;
            var animTimer = new System.Windows.Forms.Timer { Interval = 40 };
            var logoBox = new PictureBox { Left = 12, Top = 9, Width = 28, Height = 28, BackColor = Color.Transparent };
            logoBox.Paint += (s, e) =>
            {
                e.Graphics.SmoothingMode = System.Drawing.Drawing2D.SmoothingMode.AntiAlias;
                var col = issues.Count > 0 ? Color.FromArgb(244, 63, 94) : Color.FromArgb(16, 185, 129);
                using (var b = new SolidBrush(col)) e.Graphics.FillEllipse(b, 3, 3, 22, 22);
                if (isSpinning)
                {
                    using (var p = new Pen(Color.FromArgb(56, 189, 248), 2.5f))
                        e.Graphics.DrawArc(p, 1, 1, 26, 26, animAngle, 120);
                }
                using (var f = new Font("Segoe UI", 9.5f, FontStyle.Bold))
                using (var tb = new SolidBrush(Color.FromArgb(2, 6, 23)))
                {
                    var sf = new StringFormat { Alignment = StringAlignment.Center, LineAlignment = StringAlignment.Center };
                    e.Graphics.DrawString("W", f, tb, new RectangleF(3, 3, 22, 22), sf);
                }
            };
            animTimer.Tick += (s, e) => { animAngle = (animAngle + 18f) % 360f; logoBox.Invalidate(); };
            form.FormClosed += (s, e) => animTimer.Dispose();

            var titleLbl = new Label
            {
                Text = issues.Count > 0 ? string.Format("WriteFlow AI • {0} suggestion(s)", issues.Count) : "WriteFlow AI • Looking good ✓",
                Left = 48,
                Top = 13,
                Width = 370,
                Height = 22,
                ForeColor = Color.FromArgb(15, 23, 42),
                Font = new Font("Segoe UI", 10f, FontStyle.Bold)
            };
            var topClose = new Button
            {
                Text = "×",
                Left = 500,
                Top = 8,
                Width = 30,
                Height = 30,
                FlatStyle = FlatStyle.Flat,
                BackColor = Color.Transparent,
                ForeColor = Color.FromArgb(148, 163, 184),
                Font = new Font("Segoe UI", 12f, FontStyle.Bold),
                Cursor = Cursors.Hand
            };
            topClose.FlatAppearance.BorderSize = 0;
            topClose.Click += (s, e) => form.Close();
            header.Controls.AddRange(new Control[] { logoBox, titleLbl, topClose });

            var listPanel = new FlowLayoutPanel
            {
                Dock = DockStyle.Fill,
                AutoScroll = true,
                FlowDirection = FlowDirection.TopDown,
                WrapContents = false,
                Padding = new Padding(10)
            };

            if (issues.Count == 0)
            {
                listPanel.Controls.Add(new Label
                {
                    Text = "✓ No offline grammar or spelling issues found.\r\nYou can also run Cloud AI Rewrite below when online.",
                    AutoSize = true,
                    ForeColor = Color.FromArgb(71, 85, 105),
                    Font = new Font("Segoe UI", 9.5f)
                });
            }
            else
            {
                foreach (var iss in issues)
                {
                    var issCopy = iss;
                    var row = new Panel
                    {
                        Width = 486,
                        Height = 62,
                        BackColor = Color.FromArgb(248, 250, 252),
                        Margin = new Padding(0, 0, 0, 8),
                        Padding = new Padding(8)
                    };
                    var lbl = new Label
                    {
                        Text = string.Format("[{0}] {1}", issCopy.Category, issCopy.Message),
                        Left = 8,
                        Top = 6,
                        Width = 336,
                        Height = 48,
                        ForeColor = Color.FromArgb(15, 23, 42),
                        Font = new Font("Segoe UI", 8.5f)
                    };
                    var btnFix = new Button
                    {
                        Text = string.IsNullOrEmpty(issCopy.Replacement) ? "Remove" : issCopy.Replacement,
                        Left = 350,
                        Top = 14,
                        Width = 96,
                        Height = 30,
                        BackColor = Color.FromArgb(16, 185, 129),
                        ForeColor = Color.FromArgb(2, 6, 23),
                        FlatStyle = FlatStyle.Flat,
                        Font = new Font("Segoe UI", 8.5f, FontStyle.Bold)
                    };
                    var btnIgnore = new Button
                    {
                        Text = "×",
                        Left = 452,
                        Top = 14,
                        Width = 28,
                        Height = 30,
                        BackColor = Color.FromArgb(226, 232, 240),
                        ForeColor = Color.FromArgb(71, 85, 105),
                        FlatStyle = FlatStyle.Flat,
                        Font = new Font("Segoe UI", 9f, FontStyle.Bold)
                    };
                    btnIgnore.Click += (s, e) =>
                    {
                        LearnedRuleStore.IgnoreWord(issCopy.Original);
                        LearnedRuleStore.SyncDictionaryWordAsync(ActiveApiBase, _token, issCopy.Original);
                        LearnedRuleStore.PushPreferencesAsync(ActiveApiBase, _token);
                        _lastIssues = LocalOfflineEngine.Check(text);
                        form.Close();
                    };
                    btnFix.Click += (s, e) =>
                    {
                        _undoText = text;
                        _undoEl = targetEl;
                        _undoHwnd = targetHwnd;
                        string updated = text.Substring(0, issCopy.Offset) + issCopy.Replacement + text.Substring(issCopy.Offset + issCopy.Length);
                        LearnedRuleStore.RememberPersonal(issCopy.Original, issCopy.Replacement);
                        LearnedRuleStore.SyncLearnAsync(ActiveApiBase, _token, issCopy.Original, issCopy.Replacement, _mode);
                        LearnedRuleStore.PushPreferencesAsync(ActiveApiBase, _token);
                        WriteElementText(targetEl, targetHwnd, updated);
                        _lastText = updated;
                        _lastIssues = LocalOfflineEngine.Check(updated);
                        form.Close();
                    };
                    row.Controls.Add(lbl);
                    row.Controls.Add(btnFix);
                    row.Controls.Add(btnIgnore);
                    listPanel.Controls.Add(row);
                }
            }

            var bottom = new FlowLayoutPanel
            {
                Dock = DockStyle.Bottom,
                Height = 80,
                FlowDirection = FlowDirection.RightToLeft,
                Padding = new Padding(8),
                BackColor = Color.FromArgb(248, 250, 252)
            };

            var btnClose = new Button { Text = "Close", Width = 68, Height = 28, BackColor = Color.FromArgb(226, 232, 240), ForeColor = Color.FromArgb(15, 23, 42), FlatStyle = FlatStyle.Flat };
            btnClose.Click += (s, e) => form.Close();
            bottom.Controls.Add(btnClose);

            var rewriteMark = new AnimatedBrandMark { Margin = new Padding(5, 3, 3, 3) };
            var extraToneBox = new ComboBox
            {
                Width = 96,
                Height = 28,
                DropDownStyle = ComboBoxStyle.DropDownList,
                Font = new Font("Segoe UI", 8.5f)
            };
            extraToneBox.Items.AddRange(new object[] { "executive", "casual", "academic" });
            extraToneBox.SelectedIndex = 0;
            var btnExtraTone = new Button { Text = "Apply Tone", Width = 80, Height = 28, BackColor = Color.FromArgb(224, 242, 254), ForeColor = Color.FromArgb(3, 105, 161), FlatStyle = FlatStyle.Flat, Font = new Font("Segoe UI", 8.5f, FontStyle.Bold) };
            var btnConcise = new Button { Text = "Concise", Width = 68, Height = 28, BackColor = Color.FromArgb(224, 242, 254), ForeColor = Color.FromArgb(3, 105, 161), FlatStyle = FlatStyle.Flat, Font = new Font("Segoe UI", 8.5f, FontStyle.Bold) };
            var btnProf = new Button { Text = "Professional", Width = 90, Height = 28, BackColor = Color.FromArgb(224, 242, 254), ForeColor = Color.FromArgb(3, 105, 161), FlatStyle = FlatStyle.Flat, Font = new Font("Segoe UI", 8.5f, FontStyle.Bold) };
            var btnAi = new Button { Text = "✨ Fluent", Width = 80, Height = 28, BackColor = Color.FromArgb(56, 189, 248), ForeColor = Color.FromArgb(2, 6, 23), FlatStyle = FlatStyle.Flat, Font = new Font("Segoe UI", 8.5f, FontStyle.Bold) };

            Action<string, Button> runTone = async (rewriteMode, clickedBtn) =>
            {
                _mode = rewriteMode;
                string stage1 = issues.Count > 0 ? LocalOfflineEngine.ApplyAll(text, issues) : text;
                string cached = GetCachedAiRewrite(stage1, rewriteMode);
                if (!string.IsNullOrEmpty(cached))
                {
                    _undoText = text;
                    _undoEl = targetEl;
                    _undoHwnd = targetHwnd;
                    LearnedRuleStore.SyncLearnAsync(ActiveApiBase, _token, text, cached, rewriteMode);
                    WriteElementText(targetEl, targetHwnd, cached);
                    _lastText = cached;
                    _lastIssues = LocalOfflineEngine.Check(cached);
                    form.Close();
                    return;
                }
                string origLabel = clickedBtn.Text;
                clickedBtn.Enabled = false;
                clickedBtn.Text = "...";
                rewriteMark.Start();
                form.Enabled = false;
                try
                {
                    _undoText = text;
                    _undoEl = targetEl;
                    _undoHwnd = targetHwnd;
                    string token = _token;
                    string corrected = await Task.Run(() =>
                    {
                        string result = TryLocalCoeditRewrite(stage1, rewriteMode);
                        if (string.IsNullOrEmpty(result) && !string.IsNullOrEmpty(token))
                        {
                            try
                            {
                                var res = CallCheckApi(stage1, rewriteMode);
                                if (res.ContainsKey("corrected") && res["corrected"] != null) result = res["corrected"].ToString();
                            }
                            catch { }
                        }
                        if (string.IsNullOrEmpty(result)) result = TryLocalOllamaRewrite(stage1, rewriteMode);
                        return string.IsNullOrEmpty(result) ? stage1 : result;
                    });
                    SetCachedAiRewrite(stage1, rewriteMode, corrected);
                    LearnedRuleStore.SyncLearnAsync(ActiveApiBase, token, text, corrected, rewriteMode);
                    WriteElementText(targetEl, targetHwnd, corrected);
                    _lastText = corrected;
                    _lastIssues = LocalOfflineEngine.Check(corrected);
                    form.Close();
                }
                catch (Exception ex)
                {
                    MessageBox.Show("Offline or API error: " + ex.Message, "WriteFlow AI", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                }
                finally
                {
                    if (!form.IsDisposed) form.Enabled = true;
                    if (!rewriteMark.IsDisposed) rewriteMark.Stop();
                    if (!clickedBtn.IsDisposed)
                    {
                        clickedBtn.Enabled = true;
                        clickedBtn.Text = origLabel;
                    }
                }
            };
            btnExtraTone.Click += (s, e) => runTone(extraToneBox.SelectedItem.ToString(), btnExtraTone);
            btnConcise.Click += (s, e) => runTone("concise", btnConcise);
            btnProf.Click += (s, e) => runTone("professional", btnProf);
            btnAi.Click += (s, e) => runTone("fluent", btnAi);
            bottom.Controls.Add(btnConcise);
            bottom.Controls.Add(btnProf);
            bottom.Controls.Add(btnAi);
            bottom.Controls.Add(rewriteMark);

            if (issues.Count > 0)
            {
                var btnFixAll = new Button
                {
                    Text = "Fix All (" + issues.Count + ")",
                    Width = 96,
                    Height = 28,
                    BackColor = Color.FromArgb(16, 185, 129),
                    ForeColor = Color.FromArgb(2, 6, 23),
                    FlatStyle = FlatStyle.Flat,
                    Font = new Font("Segoe UI", 8.5f, FontStyle.Bold)
                };
                btnFixAll.Click += (s, e) =>
                {
                    _undoText = text;
                    _undoEl = targetEl;
                    _undoHwnd = targetHwnd;
                    string updated = LocalOfflineEngine.ApplyAll(text, issues);
                    foreach (var iss in issues) LearnedRuleStore.RememberPersonal(iss.Original, iss.Replacement);
                    LearnedRuleStore.SyncLearnAsync(ActiveApiBase, _token, text, updated, _mode);
                    LearnedRuleStore.PushPreferencesAsync(ActiveApiBase, _token);
                    WriteElementText(targetEl, targetHwnd, updated);
                    _lastText = updated;
                    _lastIssues = LocalOfflineEngine.Check(updated);
                    form.Close();
                };
                bottom.Controls.Add(btnFixAll);
            }
            if (!string.IsNullOrEmpty(_undoText))
            {
                var btnUndo = new Button
                {
                    Text = "Undo",
                    Width = 62,
                    Height = 28,
                    BackColor = Color.FromArgb(241, 245, 249),
                    ForeColor = Color.FromArgb(15, 23, 42),
                    FlatStyle = FlatStyle.Flat,
                    Font = new Font("Segoe UI", 8.5f, FontStyle.Bold)
                };
                btnUndo.Click += (s, e) =>
                {
                    form.Close();
                    PerformUndo();
                };
                bottom.Controls.Add(btnUndo);
            }
            bottom.Controls.Add(btnExtraTone);
            bottom.Controls.Add(extraToneBox);

            string stage1Now = issues.Count > 0 ? LocalOfflineEngine.ApplyAll(text, issues) : text;
            string precomputed = GetCachedAiRewrite(stage1Now, _mode);
            if (!string.IsNullOrEmpty(precomputed) && precomputed != text)
            {
                var btnApplyReady = new Button
                {
                    Text = "⚡ Apply",
                    Width = 74,
                    Height = 28,
                    BackColor = Color.FromArgb(16, 185, 129),
                    ForeColor = Color.FromArgb(2, 6, 23),
                    FlatStyle = FlatStyle.Flat,
                    Font = new Font("Segoe UI", 8.5f, FontStyle.Bold)
                };
                btnApplyReady.Click += (s, e) =>
                {
                    _undoText = text;
                    _undoEl = targetEl;
                    _undoHwnd = targetHwnd;
                    LearnedRuleStore.SyncLearnAsync(ActiveApiBase, _token, text, precomputed, _mode);
                    WriteElementText(targetEl, targetHwnd, precomputed);
                    _lastText = precomputed;
                    _lastIssues = LocalOfflineEngine.Check(precomputed);
                    form.Close();
                };
                bottom.Controls.Add(btnApplyReady);
            }

            form.Controls.Add(listPanel);
            form.Controls.Add(header);
            form.Controls.Add(bottom);
            form.ShowDialog();
        }

        private void OnHotkeyPressed()
        {
            IntPtr targetWindow = GetForegroundWindow();
            string previousClipboard = "";
            try { if (Clipboard.ContainsText()) previousClipboard = Clipboard.GetText(); Clipboard.Clear(); } catch { }
            SendKeys.SendWait("^c");
            Thread.Sleep(160);
            string selectedText = "";
            try { if (Clipboard.ContainsText()) selectedText = Clipboard.GetText(); } catch { }

            if (string.IsNullOrWhiteSpace(selectedText))
            {
                _trayIcon.ShowBalloonTip(2000, "WriteFlow AI", "No text selected.", ToolTipIcon.Info);
                return;
            }
            var issues = LocalOfflineEngine.Check(selectedText);
            if (issues.Count > 0)
            {
                _undoText = selectedText;
                _undoEl = null;
                _undoHwnd = targetWindow;
                string fixedText = LocalOfflineEngine.ApplyAll(selectedText, issues);
                Clipboard.SetText(fixedText);
                if (targetWindow != IntPtr.Zero) { SetForegroundWindow(targetWindow); Thread.Sleep(100); SendKeys.SendWait("^v"); }
                if (!string.IsNullOrEmpty(previousClipboard))
                {
                    Thread.Sleep(120);
                    try { Clipboard.SetText(previousClipboard); } catch { }
                }
                _trayIcon.ShowBalloonTip(1500, "WriteFlow Offline", "Fixed " + issues.Count + " issue(s) in <5ms!", ToolTipIcon.Info);
            }
            else if (!string.IsNullOrEmpty(previousClipboard))
            {
                try { Clipboard.SetText(previousClipboard); } catch { }
                _trayIcon.ShowBalloonTip(1500, "WriteFlow Offline", "✓ Looking good!", ToolTipIcon.Info);
            }
        }

        private void LearnFromManualEdit(string prevText, string currText, List<LocalIssue> prevIssues)
        {
            if (string.IsNullOrWhiteSpace(prevText) || string.IsNullOrWhiteSpace(currText) || prevIssues == null || prevIssues.Count == 0) return;
            try
            {
                string[] wPrev = prevText.Trim().Split(new[] { ' ', '\r', '\n', '\t' }, StringSplitOptions.RemoveEmptyEntries);
                string[] wCurr = currText.Trim().Split(new[] { ' ', '\r', '\n', '\t' }, StringSplitOptions.RemoveEmptyEntries);
                if (wPrev.Length != wCurr.Length) return;
                int diffIdx = -1;
                for (int i = 0; i < wPrev.Length; i++)
                {
                    if (wPrev[i] != wCurr[i])
                    {
                        if (diffIdx >= 0) return;
                        diffIdx = i;
                    }
                }
                if (diffIdx < 0) return;
                string oldW = wPrev[diffIdx].Trim('.', ',', '!', '?', ';', ':');
                string newW = wCurr[diffIdx].Trim('.', ',', '!', '?', ';', ':');
                if (oldW.Length < 3 || newW.Length < 2 || oldW.Equals(newW, StringComparison.OrdinalIgnoreCase)) return;
                foreach (var iss in prevIssues)
                {
                    if (iss.Original != null && iss.Original.Equals(oldW, StringComparison.OrdinalIgnoreCase))
                    {
                        LearnedRuleStore.RememberPersonal(oldW, newW);
                        LearnedRuleStore.SyncLearnAsync(ActiveApiBase, _token, oldW, newW, _mode);
                        LearnedRuleStore.PushPreferencesAsync(ActiveApiBase, _token);
                        break;
                    }
                }
            }
            catch { }
        }

        private void ShowWordPreferencesDialog()
        {
            var form = new Form
            {
                Text = "WriteFlow — Word Preferences",
                Width = 460,
                Height = 380,
                StartPosition = FormStartPosition.CenterScreen,
                TopMost = true,
                FormBorderStyle = FormBorderStyle.FixedDialog,
                MaximizeBox = false,
                BackColor = Color.FromArgb(15, 23, 42),
                ForeColor = Color.FromArgb(241, 245, 249)
            };
            var list = new ListBox { Left = 14, Top = 14, Width = 416, Height = 220, BackColor = Color.FromArgb(2, 6, 23), ForeColor = Color.White };
            Action reload = () =>
            {
                list.Items.Clear();
                foreach (var kv in LearnedRuleStore.GetPersonalSnapshot())
                    list.Items.Add(kv.Key + " -> " + kv.Value);
            };
            reload();

            var txtWrong = new TextBox { Left = 14, Top = 248, Width = 155 };
            var lblArrow = new Label { Text = "→", Left = 175, Top = 250, Width = 20 };
            var txtPref = new TextBox { Left = 198, Top = 248, Width = 155 };
            var btnAdd = new Button { Text = "Add", Left = 360, Top = 246, Width = 70, Height = 25, BackColor = Color.FromArgb(16, 185, 129), ForeColor = Color.FromArgb(2, 6, 23), FlatStyle = FlatStyle.Flat };
            btnAdd.Click += (s, e) =>
            {
                LearnedRuleStore.RememberPersonal(txtWrong.Text, txtPref.Text);
                LearnedRuleStore.PushPreferencesAsync(ActiveApiBase, _token);
                txtWrong.Clear();
                txtPref.Clear();
                reload();
            };

            var btnDel = new Button { Text = "Delete Selected", Left = 14, Top = 290, Width = 130, Height = 28, BackColor = Color.FromArgb(30, 41, 59), ForeColor = Color.White, FlatStyle = FlatStyle.Flat };
            btnDel.Click += (s, e) =>
            {
                if (list.SelectedItem == null) return;
                string line = list.SelectedItem.ToString();
                int idx = line.IndexOf(" -> ");
                if (idx > 0)
                {
                    LearnedRuleStore.RemovePersonal(line.Substring(0, idx));
                    LearnedRuleStore.PushPreferencesAsync(ActiveApiBase, _token);
                }
                reload();
            };

            var btnClose = new Button { Text = "Close", Left = 350, Top = 290, Width = 80, Height = 28, BackColor = Color.FromArgb(30, 41, 59), ForeColor = Color.White, FlatStyle = FlatStyle.Flat };
            btnClose.Click += (s, e) => form.Close();

            form.Controls.AddRange(new Control[] { list, txtWrong, lblArrow, txtPref, btnAdd, btnDel, btnClose });
            form.ShowDialog();
        }

        private void EnsureLocalCoeditServerAsync()
        {
            ThreadPool.QueueUserWorkItem(_ =>
            {
                try
                {
                    var h = (HttpWebRequest)WebRequest.Create("http://127.0.0.1:8765/health");
                    h.Timeout = 1000;
                    using (var r = (HttpWebResponse)h.GetResponse()) { return; }
                }
                catch { }
                try
                {
                    string exeDir = Path.GetDirectoryName(Application.ExecutablePath);
                    string scriptPath = Path.Combine(exeDir, "coedit_server.py");
                    string rootDir = Path.GetFullPath(Path.Combine(exeDir, "..", ".."));
                    string pyw = Path.Combine(rootDir, "backend", ".venv", "Scripts", "pythonw.exe");
                    if (!File.Exists(pyw)) pyw = Path.Combine(rootDir, "backend", ".venv", "Scripts", "python.exe");
                    if (File.Exists(scriptPath) && File.Exists(pyw))
                    {
                        Process.Start(new ProcessStartInfo
                        {
                            FileName = pyw,
                            Arguments = "\"" + scriptPath + "\"",
                            CreateNoWindow = true,
                            UseShellExecute = false,
                            WindowStyle = ProcessWindowStyle.Hidden
                        });
                    }
                }
                catch { }
            });
        }

        private string GetCachedAiRewrite(string stage1Text, string mode)
        {
            if (string.IsNullOrEmpty(stage1Text)) return null;
            string key = (mode ?? "fluent") + "\n" + stage1Text;
            lock (_aiCacheLock)
            {
                string val;
                return _aiCache.TryGetValue(key, out val) ? val : null;
            }
        }

        private void SetCachedAiRewrite(string stage1Text, string mode, string corrected)
        {
            if (string.IsNullOrEmpty(stage1Text) || string.IsNullOrEmpty(corrected)) return;
            string key = (mode ?? "fluent") + "\n" + stage1Text;
            lock (_aiCacheLock)
            {
                if (_aiCache.Count > 64) _aiCache.Clear();
                _aiCache[key] = corrected;
            }
        }

        private void PrecomputeAiRewriteAsync(string rawText, List<LocalIssue> rawIssues, string mode)
        {
            if (string.IsNullOrWhiteSpace(rawText) || rawText.Trim().Length < 12) return;
            string stage1 = rawIssues != null && rawIssues.Count > 0 ? LocalOfflineEngine.ApplyAll(rawText, rawIssues) : rawText;
            if (!string.IsNullOrEmpty(GetCachedAiRewrite(stage1, mode))) return;
            string key = (mode ?? "fluent") + "\n" + stage1;
            lock (_aiCacheLock)
            {
                if (_aiInFlightKey == key) return;
                _aiInFlightKey = key;
            }
            ThreadPool.QueueUserWorkItem(_ =>
            {
                try
                {
                    string res = TryLocalCoeditRewrite(stage1, mode);
                    if (!string.IsNullOrEmpty(res)) SetCachedAiRewrite(stage1, mode, res);
                }
                finally
                {
                    lock (_aiCacheLock) { if (_aiInFlightKey == key) _aiInFlightKey = null; }
                }
            });
        }

        private string TryLocalCoeditRewrite(string text, string mode)
        {
            try
            {
                var req = (HttpWebRequest)WebRequest.Create("http://127.0.0.1:8765/rewrite");
                req.Method = "POST";
                req.Timeout = 25000;
                req.ReadWriteTimeout = 25000;
                req.ContentType = "application/json";
                string payload = _json.Serialize(new Dictionary<string, object> { { "text", text }, { "mode", mode } });
                byte[] bytes = Encoding.UTF8.GetBytes(payload);
                using (var stream = req.GetRequestStream()) stream.Write(bytes, 0, bytes.Length);
                using (var resp = (HttpWebResponse)req.GetResponse())
                using (var reader = new StreamReader(resp.GetResponseStream(), Encoding.UTF8))
                {
                    var res = _json.Deserialize<Dictionary<string, object>>(reader.ReadToEnd());
                    return res.ContainsKey("corrected") && res["corrected"] != null ? res["corrected"].ToString().Trim() : null;
                }
            }
            catch { return null; }
        }

        private string TryLocalOllamaRewrite(string text, string mode)
        {
            try
            {
                var tagsReq = (HttpWebRequest)WebRequest.Create("http://127.0.0.1:11434/api/tags");
                tagsReq.Timeout = 1200;
                string modelName = null;
                using (var tagsResp = (HttpWebResponse)tagsReq.GetResponse())
                using (var reader = new StreamReader(tagsResp.GetResponseStream(), Encoding.UTF8))
                {
                    var tagsData = _json.Deserialize<Dictionary<string, object>>(reader.ReadToEnd());
                    var models = tagsData.ContainsKey("models") ? tagsData["models"] as System.Collections.IEnumerable : null;
                    if (models != null)
                    {
                        foreach (var mObj in models)
                        {
                            var mDict = mObj as Dictionary<string, object>;
                            if (mDict != null && mDict.ContainsKey("name"))
                            {
                                string n = mDict["name"].ToString();
                                if (!n.Contains("embed")) { modelName = n; break; }
                            }
                        }
                    }
                }
                if (string.IsNullOrEmpty(modelName)) return null;

                string prompt = "You are an expert Grammarly-level English editor. Fix all spelling, grammar, tense, missing words, and punctuation errors in " + (_lang == "en-GB" ? "British English" : "American English") + ". Return ONLY the corrected text.\n\nText:\n" + text;
                var req = (HttpWebRequest)WebRequest.Create("http://127.0.0.1:11434/api/generate");
                req.Method = "POST";
                req.Timeout = 150000;
                req.ReadWriteTimeout = 150000;
                req.ContentType = "application/json";
                string payload = _json.Serialize(new Dictionary<string, object>
                {
                    { "model", modelName },
                    { "prompt", prompt },
                    { "stream", false },
                    { "keep_alive", "30m" },
                    { "options", new Dictionary<string, object> { { "temperature", 0.1 } } }
                });
                byte[] bytes = Encoding.UTF8.GetBytes(payload);
                using (var stream = req.GetRequestStream()) stream.Write(bytes, 0, bytes.Length);
                using (var resp = (HttpWebResponse)req.GetResponse())
                using (var reader = new StreamReader(resp.GetResponseStream(), Encoding.UTF8))
                {
                    var res = _json.Deserialize<Dictionary<string, object>>(reader.ReadToEnd());
                    return res.ContainsKey("response") && res["response"] != null ? res["response"].ToString().Trim() : null;
                }
            }
            catch { return null; }
        }

        private Dictionary<string, object> CallCheckApi(string text, string mode)
        {
            var req = (HttpWebRequest)WebRequest.Create(ActiveApiBase + "/check");
            req.Method = "POST";
            req.Timeout = 35000;
            req.ReadWriteTimeout = 35000;
            req.ContentType = "application/json";
            req.Headers["Authorization"] = "Bearer " + _token;
            string payload = _json.Serialize(new Dictionary<string, object>
            {
                { "text", text }, { "mode", mode }, { "lang", _lang }, { "fast", false }
            });
            byte[] bytes = Encoding.UTF8.GetBytes(payload);
            using (var stream = req.GetRequestStream()) stream.Write(bytes, 0, bytes.Length);
            using (var resp = (HttpWebResponse)req.GetResponse())
            using (var reader = new StreamReader(resp.GetResponseStream(), Encoding.UTF8))
            {
                return _json.Deserialize<Dictionary<string, object>>(reader.ReadToEnd());
            }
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
            var btnSignup = new Button { Text = "Create Account", Left = 100, Top = 100, Width = 120, Height = 28 };
            btnSignup.Click += (s, e) => { try { Process.Start(ActiveWebBase + "/"); } catch { } };
            var btnLogin = new Button { Text = "Sign In", Left = 245, Top = 100, Width = 80, Height = 28 };
            btnLogin.Click += (s, e) =>
            {
                try
                {
                    var req = (HttpWebRequest)WebRequest.Create(ActiveApiBase + "/auth/login");
                    req.Method = "POST";
                    req.ContentType = "application/json";
                    string payload = _json.Serialize(new Dictionary<string, string> { { "email", txtEmail.Text.Trim() }, { "password", txtPass.Text } });
                    byte[] bytes = Encoding.UTF8.GetBytes(payload);
                    using (var stream = req.GetRequestStream()) stream.Write(bytes, 0, bytes.Length);
                    using (var resp = (HttpWebResponse)req.GetResponse())
                    using (var reader = new StreamReader(resp.GetResponseStream(), Encoding.UTF8))
                    {
                        var data = _json.Deserialize<Dictionary<string, object>>(reader.ReadToEnd());
                        _token = data["access_token"].ToString();
                        File.WriteAllText(_tokenPath, _token);
                        LearnedRuleStore.SyncPreferencesAsync(ActiveApiBase, _token);
                        form.Close();
                    }
                }
                catch (Exception ex) { MessageBox.Show("Login failed: " + ex.Message, "WriteFlow AI", MessageBoxButtons.OK, MessageBoxIcon.Error); }
            };
            form.Controls.AddRange(new Control[] { lblEmail, txtEmail, lblPass, txtPass, btnSignup, btnLogin });
            form.AcceptButton = btnLogin;
            form.ShowDialog();
        }

        private void ExitApp()
        {
            _watchTimer.Stop();
            _precomputeTimer.Stop();
            _underlineOverlay.Close();
            _pill.Close();
            UnregisterHotKey(_hotkeyWindow.Handle, HOTKEY_ID);
            _hotkeyWindow.Dispose();
            _trayIcon.Visible = false;
            Application.Exit();
        }
    }
}
