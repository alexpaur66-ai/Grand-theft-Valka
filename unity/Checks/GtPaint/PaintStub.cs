// Capture the same per-renderer value copies as SetPropertyBlock. Shader
// execution and color space conversion still require a rendering test.
namespace UnityEngine
{
    static class Shader
    {
        public static int PropertyToID(string key) =>
            key == "_BaseColor" ? 1 : throw new System.ArgumentException(key);
    }

    readonly struct Vector4
    {
        public static Vector4 one => new Vector4(1, 1, 1, 1);
        public readonly (float R, float G, float B, float A) Value;
        public Vector4(float r, float g, float b, float a) => Value = (r, g, b, a);
    }

    sealed class MaterialPropertyBlock
    {
        public Vector4 Tint;
        public void SetVector(int key, Vector4 tint)
        {
            if (key != Shader.PropertyToID("_BaseColor")) throw new System.ArgumentException();
            Tint = tint;
        }
    }

    sealed class MeshRenderer
    {
        public Vector4? Tint;
        public int Writes;
        public void SetPropertyBlock(MaterialPropertyBlock block)
        {
            Tint = block?.Tint;
            Writes++;
        }
    }
}
