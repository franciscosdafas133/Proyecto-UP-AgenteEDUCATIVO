import { redirect } from "next/navigation";

// La revisión de textos a mano vive dentro del chat (clip junto a la caja de texto).
export default function FotoPage() {
  redirect("/?foto");
}
