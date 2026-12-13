import Link from "next/link";
import Image from "next/image";

export default function Wordmark({onClick, linked = true}: {onClick?: () => void; linked?: boolean}) {
  const identity = <>
    <Image className="wordmark-mark" src="/cargomatch-mark.svg" width={32} height={32} alt="" unoptimized />
    <span>Cargo<strong>Match</strong></span>
  </>;

  if (!linked) return <span className="wordmark">{identity}</span>;
  return <Link href="/" className="wordmark" aria-label="CargoMatch home" onClick={onClick}>
    {identity}
  </Link>;
}
