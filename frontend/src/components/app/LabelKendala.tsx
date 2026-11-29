import { cn } from '@/lib/utils'

/** Penanda hard (hitam) dan soft (jingga), dipakai di panel kiri dan area hasil supaya keduanya mudah dibedakan. */
export default function LabelKendala({ jenis }: { jenis: 'hard' | 'soft' }) {
  return (
    <span
      className={cn(
        'shrink-0 rounded-full border px-2.5 py-0.5 text-[11px] font-semibold tracking-wide uppercase',
        jenis === 'hard' ? 'border-tinta bg-tinta text-white' : 'border-aksen bg-aksen/15 text-tinta'
      )}
    >
      {jenis} constraint
    </span>
  )
}
