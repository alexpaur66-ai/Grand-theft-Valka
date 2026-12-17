using System;
using PragueDrive;
using UnityEngine;
using UnityEngine.Rendering;

static class MirrorFixture
{
    static void Require(bool ok, string message)
    {
        if (!ok) throw new Exception(message);
    }

    static GameObject Child(GameObject parent, string name)
    {
        var child=new GameObject(name);
        child.transform.SetParent(parent.transform,false);
        return child;
    }

    static void Advance()
    {
        ++Time.frameCount;
        Time.unscaledTimeAsDouble += .1;
    }

    internal static void Run()
    {
        var gt=new GameObject("active GT");
        var shell=Child(gt,"body").AddComponent<MeshRenderer>();
        var door=Child(gt,"doorL").AddComponent<MeshRenderer>();
        var wheel=Child(gt,"wheelRear").AddComponent<MeshRenderer>();
        wheel.forceRenderingOff=true;
        var cabin=Child(gt,"cockpit");
        var glass=Child(Child(cabin,"rearGlass"),"chrome").AddComponent<MeshRenderer>();
        var exterior=Child(new GameObject("independent city"),"wall").AddComponent<MeshRenderer>();
        var cross=Child(new GameObject("independent crossover"),"driver").AddComponent<MeshRenderer>();
        var original=new Material(new Shader());
        glass.sharedMaterial=original;
        var mirror=cabin.AddComponent<CabinMirror>();
        var main=new GameObject("Main camera").AddComponent<Camera>();
        main.cullingMask=27;
        var outer=new RenderTexture(4,4,16,RenderTextureFormat.ARGB32,RenderTextureReadWrite.sRGB);
        RenderTexture.active=outer;
        int requests=0;
        bool throwInRender=false;
        MeshRenderer glove=null;
        RenderPipeline.OnRender=(rear,target) =>
        {
            requests++;
            Require(rear.nearClipPlane==.08f && rear.farClipPlane==110, "wrong rear lens planes");
            Require(rear.cullingMask==27, "main culling layers changed");
            Require(shell.forceRenderingOff && door.forceRenderingOff && wheel.forceRenderingOff &&
                    glass.forceRenderingOff && (!glove || glove.forceRenderingOff), "GT leaked into rear image");
            Require(!exterior.forceRenderingOff && !cross.forceRenderingOff, "unrelated exterior object hidden");
            mirror.UpdateGlass(main,true,gt.transform);
            RenderTexture.active=target.destination;
            rear.targetTexture=target.destination;
            if (throwInRender) throw new InvalidOperationException("injected camera request failure");
        };
        Application.isBatchMode = true;
        mirror.UpdateGlass(main, true, gt.transform);
        Application.isBatchMode = false;
        Camera.current = main;
        mirror.UpdateGlass(main, true, gt.transform);
        Camera.current = null;
        Require(requests == 0 && glass.sharedMaterial == original, "Captured during batch or nested camera render");
        Advance();
        mirror.UpdateGlass(main,true,gt.transform);
        Require(requests==1 && glass.sharedMaterial!=original, "first capture or nested guard failed");
        Require(!shell.forceRenderingOff && !door.forceRenderingOff && wheel.forceRenderingOff &&
                !glass.forceRenderingOff && RenderTexture.active==outer, "flags or render target leaked");

        glove=Child(cabin,"driving gloves added after first capture").AddComponent<MeshRenderer>();
        Advance();
        mirror.UpdateGlass(main,true,gt.transform);
        Require(!glove.forceRenderingOff, "new renderer was not restored after its first frame");
        long bytes=GC.GetAllocatedBytesForCurrentThread();
        for (int i=0;i<100;++i)
        {
            Advance();
            mirror.UpdateGlass(main,true,gt.transform);
        }
        Require(requests==102, "nested request was accepted");
        Require(GC.GetAllocatedBytesForCurrentThread()==bytes, "warm capture allocated managed memory");

        mirror.UpdateGlass(main,false,gt.transform);
        Require(glass.sharedMaterial==original, "disabling the mirror lost the original reflection");
        Advance();
        mirror.UpdateGlass(main,true,gt.transform);
        Require(glass.sharedMaterial!=original, "mirror did not resume");

        throwInRender=true;
        Advance();
        mirror.UpdateGlass(main,true,gt.transform);
        Require(mirror.Failed && glass.sharedMaterial==original, "render failure did not restore original glass");
        Require(!glove.forceRenderingOff && !shell.forceRenderingOff && !door.forceRenderingOff &&
                wheel.forceRenderingOff && RenderTexture.active==outer, "failure leaked renderer flags or render target");

        RenderPipeline.Available=false;
        mirror=cabin.AddComponent<CabinMirror>();
        Advance();
        mirror.UpdateGlass(main,true,gt.transform);
        Require(mirror.Failed && glass.sharedMaterial==original, "unsupported rear camera lost fallback");
        Require(!shell.forceRenderingOff && !door.forceRenderingOff && wheel.forceRenderingOff, "setup failure touched vehicle flags");
        Console.WriteLine("PASS capture, scoped GT exclusion, nesting, failure restore, static fallback, and zero warm allocations");
    }
}
