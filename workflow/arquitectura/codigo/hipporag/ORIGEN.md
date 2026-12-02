# Origen de esta copia

Esta carpeta es una copia de trabajo del código oficial de HippoRAG 2, fijada a un commit exacto.

| Campo | Valor |
|---|---|
| Remoto | https://github.com/OSU-NLP-Group/HippoRAG |
| Commit | `d5c8329422e0a0b834a15874545cb6a74b4f9b26` (corto `d5c8329`) |
| Fecha del commit | 2026-10-06 |
| Mensaje | feat(plugin): add Claude Code plugin and marketplace for the MCP server |
| Licencia | MIT (ver `LICENSE`) |
| Autores | OSU NLP Group (mismos del paper) |

## Qué se excluyó a propósito

- `outputs/` — resultados locales de corridas; vacío aquí.
- `reproduce/dataset/` — ~41 MB. Para el ejemplo oficial del día 3, bajarlo del remoto:

```bash
# desde la raíz de esta copia
git clone --filter=blob:none --sparse https://github.com/OSU-NLP-Group/HippoRAG.git /tmp/hipporag-dataset
cd /tmp/hipporag-dataset
git sparse-checkout set reproduce/dataset
git checkout d5c8329422e0a0b834a15874545cb6a74b4f9b26
cp -a reproduce/dataset/* /ruta/a/este/proyecto/workflow/arquitectura/codigo/hipporag/reproduce/dataset/
```

O clonar el repo completo en `/tmp` y copiar solo `reproduce/dataset`. El dataset oficial no se usa en este producto; el material lo aporta el curso.

## Regla de trabajo

1. El método no se reescribe.
2. Los cambios de idioma y de modelo son solo los de AD-1, AD-2 y AD-3, cuando el usuario los apruebe.
3. Si hay que comparar con el original, el remoto y el commit de arriba son la referencia.
