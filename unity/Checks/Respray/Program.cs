using System;
using System.Collections.Generic;
using PragueDrive;
using UnityEngine;

static class Program
{
    static int Main()
    {
        Action[] tests = { AllThreeBodies, ChargeAndLedger, TooPoor, KeepColourFixesDentsOnly, DentsReset, MenuNamesRestorePaint };
        int failed = 0;
        foreach (var test in tests)
        {
            try { test(); Console.WriteLine("PASS  " + test.Method.Name); }
            catch (Exception e) { ++failed; Console.Error.WriteLine("FAIL  " + test.Method.Name + "  " + e); }
        }
        Console.WriteLine($"{tests.Length - failed}/{tests.Length} respray checks passed");
        return failed == 0 ? 0 : 1;
    }

    static void Check(bool ok, string message)
    {
        if (!ok) throw new Exception(message);
    }

    // One paint object per player body, as GtView builds them.
    static (string Name, GtPaint Paint, MeshRenderer Body, string[] Expect)[] Bodies() => new[]
    {
        ("Gt", new GtPaint(new MeshRenderer(), new MeshRenderer()), (MeshRenderer)null, new[] { "Copper", "Petrol green", "Burgundy", "Ivory" }),
        ("Crossover", new GtPaint(new MeshRenderer()), null, new[] { "Porcelain", "River blue", "Chilli red", "Forest green" }),
        ("Saloon", new GtPaint(new MeshRenderer(), saloon: true), null, new[] { "Pine", "Cream" })
    };

    static RespraySession Open(GtPaint paint, Wallet wallet, Action repair, out List<string> names)
    {
        names = RespraySession.Names(paint.Cycle, () => paint.Index, i => paint.Select(i));
        return new RespraySession(wallet, names, paint.Index, i => paint.Select(i), repair);
    }

    static void AllThreeBodies()
    {
        foreach (var b in Bodies())
        {
            for (int target = 0; target < b.Expect.Length; target++)
            {
                if (target == b.Paint.Index) continue;
                var wallet = new Wallet();
                var session = Open(b.Paint, wallet, () => { }, out var names);
                Check(string.Join(",", names) == string.Join(",", b.Expect), b.Name + " finish list " + string.Join(",", names));
                while (session.Choice != target) session.Next();
                string say = session.Pay();
                Check(b.Paint.Index == target, b.Name + " paint index after respray to " + target);
                Check(say.StartsWith(b.Expect[target]), b.Name + " message " + say);
                Check(wallet.Crowns == Wallet.Start - RespraySession.PaintPrice, b.Name + " charged");
            }
        }
    }

    static void ChargeAndLedger()
    {
        var b = Bodies()[1];
        var wallet = new Wallet();
        var session = Open(b.Paint, wallet, () => { }, out _);
        session.Next();
        Check(session.Price == RespraySession.PaintPrice && !session.KeepsColour, "price of a new colour");
        session.Pay();
        Check(wallet.Ledger.Count == 1 && wallet.Ledger[0].Crowns == -RespraySession.PaintPrice && wallet.Ledger[0].Why == "Respray", "ledger line");
        Check(session.Pay() == "" && wallet.Crowns == Wallet.Start - RespraySession.PaintPrice, "second Pay changes nothing");
    }

    static void TooPoor()
    {
        var b = Bodies()[0];
        var wallet = new Wallet();
        Check(wallet.Spend(wallet.Crowns - 100), "drain wallet");
        int repairs = 0, was = b.Paint.Index;
        var session = Open(b.Paint, wallet, () => repairs++, out _);
        session.Next();
        string say = session.Pay();
        Check(say.StartsWith("Not enough money") && wallet.Crowns == 100 && repairs == 0 && b.Paint.Index == was && !session.Done,
            "short wallet must change nothing: " + say);
    }

    static void KeepColourFixesDentsOnly()
    {
        var b = Bodies()[2];
        var wallet = new Wallet();
        int repairs = 0, was = b.Paint.Index;
        var session = Open(b.Paint, wallet, () => repairs++, out _);
        Check(session.KeepsColour && session.Price == RespraySession.DentsOnlyPrice, "starts on the current finish");
        session.Pay();
        Check(repairs == 1 && b.Paint.Index == was && wallet.Crowns == Wallet.Start - RespraySession.DentsOnlyPrice, "dents only");
    }

    // The repair callback is the game's RepairDents; here it resets a dented model.
    static void DentsReset()
    {
        var pos = new float[81 * 3];
        var nrm = new float[81 * 3];
        for (int i = 0; i < 81; i++) { pos[i * 3] = (i % 9) * .25f - 1; pos[i * 3 + 1] = (i / 9) * .25f - 1; nrm[i * 3 + 2] = 1; }
        var model = new DentModel(pos, nrm);
        Check(model.Apply(0, 0, 0, 0, 0, -1, 1f) > 0 && model.Dents > 0 && model.MaxDisplacement() > 0, "dent made");
        var b = Bodies()[1];
        var session = Open(b.Paint, new Wallet(), model.Reset, out _);
        session.Next();
        session.Pay();
        Check(model.Dents == 0 && model.MaxDisplacement() == 0f, "dents cleared by the respray");
    }

    static void MenuNamesRestorePaint()
    {
        foreach (var b in Bodies())
        {
            b.Paint.Select(b.Expect.Length - 1);
            var names = RespraySession.Names(b.Paint.Cycle, () => b.Paint.Index, i => b.Paint.Select(i));
            Check(b.Paint.Index == b.Expect.Length - 1 && names.Count == b.Expect.Length, b.Name + " paint restored after listing");
        }
    }
}
