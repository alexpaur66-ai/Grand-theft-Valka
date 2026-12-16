using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Text;

namespace PragueDrive
{
    /// <summary>
    /// Find a named street by typing part of its name, with or without Czech diacritics.
    /// Reads the same Resources/Names/Streets.txt table as StreetNames (format "streetnames,1").
    /// Project coordinates: metres, +X east, +Z north.
    /// Street names and geometry © OpenStreetMap contributors, ODbL 1.0.
    /// </summary>
    public sealed class StreetSearch
    {
        /// <summary>Why a street matched, best first.</summary>
        public enum MatchKind
        {
            /// <summary>The whole name equals the query once case and diacritics are ignored.</summary>
            Exact = 0,
            /// <summary>The name starts with the query.</summary>
            Prefix = 1,
            /// <summary>A later word of the name starts with the query ("devinem" finds "Pod Děvínem").</summary>
            WordPrefix = 2,
            /// <summary>The query appears somewhere inside the name.</summary>
            Contains = 3,
        }

        /// <summary>One street. Name keeps its correct Czech spelling.</summary>
        public readonly struct Result
        {
            /// <summary>Street name with diacritics, as in the table.</summary>
            public readonly string Name;
            public readonly MatchKind Kind;
            /// <summary>A point exactly on the longest continuous run of this street, at half its length.</summary>
            public readonly float X, Z;
            /// <summary>Length of that longest continuous run in metres.</summary>
            public readonly float LengthMetres;
            /// <summary>Approximate bounding box of every part of the street, not only the run.</summary>
            public readonly float MinX, MinZ, MaxX, MaxZ;
            /// <summary>True when the longest run is a pedestrian street or square.</summary>
            public readonly bool Pedestrian;

            public Result(string name, MatchKind kind, float x, float z, float length,
                float minX, float minZ, float maxX, float maxZ, bool pedestrian)
            {
                Name = name; Kind = kind; X = x; Z = z; LengthMetres = length;
                MinX = minX; MinZ = minZ; MaxX = maxX; MaxZ = maxZ; Pedestrian = pedestrian;
            }

            public float ExtentWidth => MaxX - MinX;
            public float ExtentDepth => MaxZ - MinZ;
            public override string ToString() => $"{Name} ({X:0.0}, {Z:0.0})";
        }

        public const string Format = "streetnames,1";
        public const int DefaultLimit = 8;
        /// <summary>Hard cap on results from one search, whatever the caller asks.</summary>
        public const int MaxLimit = 50;
        /// <summary>Longest query considered, in UTF-16 code units. A surrogate pair is never split.</summary>
        public const int MaxQueryLength = 64;

        sealed class Entry
        {
            public string Name, Folded;
            public float X, Z, Length, MinX, MinZ, MaxX, MaxZ;
            public bool Pedestrian;
            public Result Make(MatchKind kind) =>
                new Result(Name, kind, X, Z, Length, MinX, MinZ, MaxX, MaxZ, Pedestrian);
        }

        readonly Entry[] entries;   // sorted by folded name, then ordinal name
        readonly Dictionary<string, int> byName = new Dictionary<string, int>(StringComparer.Ordinal);

        public string Credit { get; }
        /// <summary>Number of searchable streets: named streets that have at least one line.</summary>
        public int Count => entries.Length;

        public StreetSearch(string table)
        {
            if (table == null) throw new ArgumentNullException(nameof(table));
            var names = new List<string> { null };
            var rows = new List<(int name, bool walk, long[] x, long[] z)>();
            float unit = 0;
            string credit = null;
            using (var reader = new StringReader(table))
            {
                if (reader.ReadLine()?.TrimStart('﻿') != Format)
                    throw new InvalidDataException("Unexpected street name table header.");
                string line;
                while ((line = reader.ReadLine()) != null)
                {
                    if (line.Length == 0) continue;
                    int comma = line.IndexOf(',');
                    if (comma < 0) throw new InvalidDataException("Malformed street name row.");
                    string key = line.Substring(0, comma), rest = line.Substring(comma + 1);
                    switch (key)
                    {
                        case "credit": credit = rest; break;
                        case "source": case "origin": break;
                        case "unit":
                            if (!float.TryParse(rest, NumberStyles.Float, CultureInfo.InvariantCulture, out unit)
                                || !(unit > 0 && unit < 1e4f))
                                throw new InvalidDataException("Invalid street name unit.");
                            break;
                        case "name":
                            if (rest.Trim().Length == 0 || rows.Count != 0)
                                throw new InvalidDataException("Street names must precede lines and be non-empty.");
                            names.Add(rest);
                            break;
                        case "line":
                            if (!(unit > 0)) throw new InvalidDataException("Missing unit before lines.");
                            string[] cells = rest.Split(',');
                            if (cells.Length < 6 || cells.Length % 2 != 0)
                                throw new InvalidDataException("Street line needs a name, kind and at least two points.");
                            int name = Integer(cells[0]), kind = Integer(cells[1]);
                            if (name < 0 || name >= names.Count || kind < 0 || kind > 1)
                                throw new InvalidDataException("Unknown street name or kind.");
                            if (kind == 1 && name == 0)
                                throw new InvalidDataException("Pedestrian streets must be named.");
                            int pts = (cells.Length - 2) / 2;
                            var xs = new long[pts]; var zs = new long[pts];
                            xs[0] = Integer(cells[2]); zs[0] = Integer(cells[3]);
                            for (int i = 1; i < pts; i++)
                            {
                                xs[i] = xs[i - 1] + Integer(cells[2 + 2 * i]);
                                zs[i] = zs[i - 1] + Integer(cells[3 + 2 * i]);
                                if (xs[i] == xs[i - 1] && zs[i] == zs[i - 1])
                                    throw new InvalidDataException("Repeated street point.");
                            }
                            if (name > 0) rows.Add((name, kind == 1, xs, zs));
                            break;
                        default: throw new InvalidDataException($"Unknown street name row '{key}'.");
                    }
                }
            }
            if (credit == null || !credit.Contains("OpenStreetMap") || !credit.Contains("ODbL"))
                throw new InvalidDataException("Missing OpenStreetMap ODbL credit.");
            if (rows.Count == 0) throw new InvalidDataException("No street lines.");
            Credit = credit;

            var perName = new List<int>[names.Count];
            for (int i = 0; i < rows.Count; i++)
                (perName[rows[i].name] ??= new List<int>()).Add(i);
            var list = new List<Entry>();
            for (int n = 1; n < names.Count; n++)
                if (perName[n] != null) list.Add(Build(names[n], perName[n], rows, unit));
            list.Sort((a, b) =>
            {
                int c = string.CompareOrdinal(a.Folded, b.Folded);
                return c != 0 ? c : string.CompareOrdinal(a.Name, b.Name);
            });
            entries = list.ToArray();
            for (int i = 0; i < entries.Length; i++) byName[entries[i].Name] = i;
        }

        static int Integer(string raw)
        {
            if (!int.TryParse(raw, NumberStyles.AllowLeadingSign, CultureInfo.InvariantCulture, out int v)
                || Math.Abs((long)v) > 1_000_000)
                throw new InvalidDataException("Invalid street coordinate.");
            return v;
        }

        // Joins lines of one street and kind end to end where exactly two line ends meet, then
        // takes the longest chain and its half-length point.
        static Entry Build(string name, List<int> ids, List<(int name, bool walk, long[] x, long[] z)> rows, float unit)
        {
            int m = ids.Count;
            var ends = new Dictionary<(long, long, bool), List<int>>();   // value: row * 2 + end
            double minX = double.MaxValue, minZ = double.MaxValue, maxX = double.MinValue, maxZ = double.MinValue;
            for (int r = 0; r < m; r++)
            {
                var row = rows[ids[r]];
                int last = row.x.Length - 1;
                for (int e = 0; e < 2; e++)
                {
                    int p = e == 0 ? 0 : last;
                    var key = (row.x[p], row.z[p], row.walk);
                    if (!ends.TryGetValue(key, out var l)) ends[key] = l = new List<int>(2);
                    l.Add(r * 2 + e);
                }
                for (int i = 0; i <= last; i++)
                {
                    minX = Math.Min(minX, row.x[i]); maxX = Math.Max(maxX, row.x[i]);
                    minZ = Math.Min(minZ, row.z[i]); maxZ = Math.Max(maxZ, row.z[i]);
                }
            }
            var link = new int[m * 2];
            for (int i = 0; i < link.Length; i++) link[i] = -1;
            foreach (var l in ends.Values)
                if (l.Count == 2 && l[0] / 2 != l[1] / 2) { link[l[0]] = l[1]; link[l[1]] = l[0]; }

            var seen = new bool[m];
            double bestLen = -1;
            List<(double x, double z)> best = null;
            bool bestWalk = false;
            for (int pass = 0; pass < 2; pass++)            // open chains first, then closed loops
                for (int r = 0; r < m; r++)
                {
                    if (seen[r]) continue;
                    int start;
                    if (link[r * 2] < 0) start = 0;
                    else if (link[r * 2 + 1] < 0) start = 1;
                    else if (pass == 1) start = 0;
                    else continue;
                    var chain = new List<(double, double)>();
                    double len = 0;
                    int cur = r, enter = start;
                    while (cur >= 0 && !seen[cur])
                    {
                        seen[cur] = true;
                        var row = rows[ids[cur]];
                        int cnt = row.x.Length;
                        for (int k = 0; k < cnt; k++)
                        {
                            int i = enter == 0 ? k : cnt - 1 - k;
                            double px = row.x[i] * (double)unit, pz = row.z[i] * (double)unit;
                            if (chain.Count > 0)
                            {
                                var (qx, qz) = chain[chain.Count - 1];
                                if (qx == px && qz == pz) continue;
                                len += Math.Sqrt((px - qx) * (px - qx) + (pz - qz) * (pz - qz));
                            }
                            chain.Add((px, pz));
                        }
                        int next = link[cur * 2 + (1 - enter)];
                        if (next < 0) break;
                        cur = next / 2; enter = next % 2;
                    }
                    if (len > bestLen)
                    {
                        bestLen = len; best = chain; bestWalk = rows[ids[r]].walk;
                    }
                }

            // Half-length point; stays exactly on a segment of the chain.
            double target = bestLen / 2, run = 0;
            double mx = best[0].x, mz = best[0].z;
            for (int i = 1; i < best.Count; i++)
            {
                double sx = best[i].x - best[i - 1].x, sz = best[i].z - best[i - 1].z;
                double s = Math.Sqrt(sx * sx + sz * sz);
                if (run + s >= target)
                {
                    double t = s > 0 ? (target - run) / s : 0;
                    mx = best[i - 1].x + sx * t; mz = best[i - 1].z + sz * t;
                    break;
                }
                run += s;
            }
            return new Entry
            {
                Name = name, Folded = Fold(name), X = (float)mx, Z = (float)mz, Length = (float)bestLen,
                MinX = (float)(minX * unit), MinZ = (float)(minZ * unit),
                MaxX = (float)(maxX * unit), MaxZ = (float)(maxZ * unit), Pedestrian = bestWalk,
            };
        }

        /// <summary>
        /// Lower-case text with Czech and other diacritics removed, runs of whitespace as one space,
        /// no leading or trailing space. Null or invalid UTF-16 gives an empty string.
        /// </summary>
        public static string Fold(string text)
        {
            if (string.IsNullOrEmpty(text)) return string.Empty;
            string d;
            try { d = text.Normalize(NormalizationForm.FormD); }
            catch (ArgumentException) { return string.Empty; }
            var sb = new StringBuilder(d.Length);
            bool space = false;
            foreach (char c in d)
            {
                var cat = CharUnicodeInfo.GetUnicodeCategory(c);
                if (cat == UnicodeCategory.NonSpacingMark) continue;
                if (char.IsWhiteSpace(c) || char.IsControl(c)) { space = sb.Length > 0; continue; }
                if (space) { sb.Append(' '); space = false; }
                sb.Append(char.ToLowerInvariant(c));
            }
            return sb.ToString();
        }

        /// <summary>
        /// Streets matching the query, best first: exact name, then names starting with the query,
        /// then a later word starting with it, then anywhere inside. Within a class the order is
        /// alphabetical, so equal input always gives equal output. At most limit results (capped at
        /// <see cref="MaxLimit"/>). Blank or unmatched queries give an empty list.
        /// </summary>
        public IReadOnlyList<Result> Search(string query, int limit = DefaultLimit)
        {
            var buffer = new Result[Math.Max(0, Math.Min(limit, MaxLimit))];
            int n = Search(query, buffer);
            if (n == buffer.Length) return Array.AsReadOnly(buffer);
            var cut = new Result[n];
            Array.Copy(buffer, cut, n);
            return Array.AsReadOnly(cut);
        }

        /// <summary>Same ordering as the list overload. Fills results and returns how many were written.</summary>
        public int Search(string query, Result[] results)
        {
            if (results == null) throw new ArgumentNullException(nameof(results));
            int cap = Math.Min(results.Length, MaxLimit);
            if (cap == 0) return 0;
            if (query != null && query.Length > MaxQueryLength)
            {
                int length = MaxQueryLength;
                if (char.IsSurrogatePair(query, length - 1)) length--;
                query = query.Substring(0, length);
            }
            string q = Fold(query);
            if (q.Length == 0) return 0;

            // Entries are alphabetical, so a single pass per class keeps each class ordered.
            int written = 0;
            for (int kind = 0; kind < 4 && written < cap; kind++)
                for (int i = 0; i < entries.Length && written < cap; i++)
                    if ((int)Classify(entries[i].Folded, q) == kind)
                        results[written++] = entries[i].Make((MatchKind)kind);
            return written;
        }

        /// <summary>The street with exactly this spelling, including diacritics.</summary>
        public bool TryGet(string name, out Result result)
        {
            if (name != null && byName.TryGetValue(name, out int i)) { result = entries[i].Make(MatchKind.Exact); return true; }
            result = default;
            return false;
        }

        internal static MatchKind Classify(string folded, string q)
        {
            if (folded.Length == q.Length && string.CompareOrdinal(folded, q) == 0) return MatchKind.Exact;
            if (folded.StartsWith(q, StringComparison.Ordinal)) return MatchKind.Prefix;
            for (int i = folded.IndexOf(' ') + 1; i > 0; i = folded.IndexOf(' ', i) + 1)
                if (string.CompareOrdinal(folded, i, q, 0, q.Length) == 0) return MatchKind.WordPrefix;
            return folded.IndexOf(q, StringComparison.Ordinal) >= 0 ? MatchKind.Contains : (MatchKind)4;
        }
    }
}
