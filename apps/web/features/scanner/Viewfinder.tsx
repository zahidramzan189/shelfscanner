"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { Camera, CameraOff, ImageUp, RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/Button";

const ACCEPT = "image/jpeg,image/png,image/webp";

/**
 * Live camera capture with an upload fallback. The captured frame is encoded as JPEG client-side;
 * all validation is repeated on the server.
 */
export function Viewfinder({ onImage, busy, maxMb }: { onImage: (file: File) => void; busy: boolean; maxMb: number }) {
  const video = useRef<HTMLVideoElement>(null);
  const stream = useRef<MediaStream | null>(null);
  const fileInput = useRef<HTMLInputElement>(null);
  const [camera, setCamera] = useState<"off" | "starting" | "on" | "denied" | "unsupported">("off");
  const [preview, setPreview] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const stop = useCallback(() => {
    stream.current?.getTracks().forEach((t) => t.stop());
    stream.current = null;
  }, []);
  useEffect(() => stop, [stop]);
  useEffect(() => () => {
    if (preview) URL.revokeObjectURL(preview);
  }, [preview]);

  async function start() {
    if (!navigator.mediaDevices?.getUserMedia) return setCamera("unsupported");
    setCamera("starting");
    try {
      stream.current = await navigator.mediaDevices.getUserMedia({ video: { facingMode: { ideal: "environment" }, width: { ideal: 1920 } }, audio: false });
      if (video.current) {
        video.current.srcObject = stream.current;
        await video.current.play();
      }
      setCamera("on");
    } catch {
      setCamera("denied");
    }
  }

  function accept(file: File) {
    setError(null);
    if (!ACCEPT.split(",").includes(file.type)) return setError("Use a JPEG, PNG or WebP image.");
    if (file.size > maxMb * 1024 * 1024) return setError(`That image is over ${maxMb} MB. Try a smaller photo.`);
    if (preview) URL.revokeObjectURL(preview);
    setPreview(URL.createObjectURL(file));
    stop();
    setCamera("off");
    onImage(file);
  }

  function capture() {
    const v = video.current;
    if (!v || !v.videoWidth) return;
    const c = document.createElement("canvas");
    c.width = v.videoWidth;
    c.height = v.videoHeight;
    c.getContext("2d")!.drawImage(v, 0, 0);
    c.toBlob((b) => b && accept(new File([b], "capture.jpg", { type: "image/jpeg" })), "image/jpeg", 0.92);
  }

  return (
    <div>
      <div
        className="relative mx-auto aspect-[3/4] overflow-hidden rounded-2xl bg-black/40 shadow-[0_40px_80px_-30px_rgba(0,0,0,.8)] ring-1 ring-white/10"
        style={{ width: "min(100%, 420px, 42vh)" }}
        onDragOver={(e) => e.preventDefault()}
        onDrop={(e) => {
          e.preventDefault();
          const f = e.dataTransfer.files?.[0];
          if (f && !busy) accept(f);
        }}
      >
        <video ref={video} className={camera === "on" ? "h-full w-full object-cover" : "hidden"} playsInline muted aria-label="Camera preview" />
        {camera !== "on" && preview && (
          // eslint-disable-next-line @next/next/no-img-element
          <img src={preview} alt="Selected book photo" className="h-full w-full object-cover" />
        )}
        {camera !== "on" && !preview && (
          <div className="flex h-full flex-col items-center justify-center gap-3 px-8 text-center text-ink-300">
            {camera === "denied" || camera === "unsupported" ? <CameraOff className="h-8 w-8" aria-hidden /> : <Camera className="h-8 w-8" aria-hidden />}
            <p className="text-sm">
              {camera === "denied"
                ? "Camera access was blocked. Allow it in your browser settings, or upload a photo instead."
                : camera === "unsupported"
                  ? "This browser can't open the camera here. Upload a photo instead."
                  : "Hold the front cover flat, fill most of the frame, and avoid glare."}
            </p>
          </div>
        )}
        {/* Frame corners */}
        <div className="pointer-events-none absolute inset-6" aria-hidden>
          {["left-0 top-0 border-l-2 border-t-2", "right-0 top-0 border-r-2 border-t-2", "left-0 bottom-0 border-l-2 border-b-2", "right-0 bottom-0 border-r-2 border-b-2"].map((c) => (
            <span key={c} className={`absolute h-8 w-8 rounded-sm border-brass ${c}`} />
          ))}
        </div>
        {busy && (
          <div className="pointer-events-none absolute inset-x-6 top-6 h-[calc(100%-3rem)]" aria-hidden style={{ ["--sweep-distance" as string]: "calc(100% - 2px)" }}>
            <div className="scan-sweep h-[2px] w-full bg-brass shadow-[0_0_18px_4px_rgba(212,166,58,.55)]" />
          </div>
        )}
      </div>

      {error && (
        <p role="alert" className="mx-auto mt-3 max-w-[420px] text-sm font-medium text-[#F5B4AE]">
          {error}
        </p>
      )}

      <div className="mx-auto mt-5 flex max-w-[420px] flex-wrap justify-center gap-2">
        {camera === "on" ? (
          <Button size="lg" variant="brass" onClick={capture} disabled={busy} className="flex-1">
            <Camera className="h-5 w-5" aria-hidden /> Take photo
          </Button>
        ) : (
          <Button size="lg" variant="brass" onClick={start} loading={camera === "starting"} disabled={busy} className="shine flex-1">
            {preview ? <RefreshCw className="h-5 w-5" aria-hidden /> : <Camera className="h-5 w-5" aria-hidden />}
            {preview ? "Retake with camera" : "Use camera"}
          </Button>
        )}
        <Button size="lg" variant="secondary" onClick={() => fileInput.current?.click()} disabled={busy} className="flex-1 border-white/15 bg-white/10 text-white hover:border-white/30 hover:bg-white/15">
          <ImageUp className="h-5 w-5" aria-hidden /> Upload photo
        </Button>
        <input
          ref={fileInput}
          type="file"
          accept={ACCEPT}
          capture="environment"
          className="sr-only"
          aria-label="Upload a book photo"
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) accept(f);
            e.target.value = "";
          }}
        />
      </div>
    </div>
  );
}
