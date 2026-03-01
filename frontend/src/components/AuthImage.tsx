import { useEffect, useState } from "react";

interface Props {
  src: string;
  alt: string;
  className?: string;
  onLoad?: () => void;
}

export default function AuthImage({ src, alt, className, onLoad }: Props) {
  const [url, setUrl] = useState<string | null>(null);

  useEffect(() => {
    const token = localStorage.getItem("token");
    fetch(src, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    })
      .then((res) => {
        if (!res.ok) return null;
        return res.blob();
      })
      .then((blob) => {
        if (blob) setUrl(URL.createObjectURL(blob));
      })
      .catch(() => {});
    return () => {
      if (url) URL.revokeObjectURL(url);
    };
  }, [src]);

  if (!url) return null;
  return (
    <img
      src={url}
      alt={alt}
      className={className}
      loading="lazy"
      onLoad={onLoad}
      style={{ filter: "saturate(1)" }}
    />
  );
}
