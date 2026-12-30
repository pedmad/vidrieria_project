# 📚 GitHub - GUIA

## Esquema de github
   - Funciona como una guia para ver como está el repositorio actual de github
   - Muestra tambien de manera grafica como esta organizado el proyecto
   - Muestra de manera grafica como están los diferentes branchs y donde está el HEAD

## 🌿 Ramas del Proyecto

| Rama | Propósito |
|------|-----------|
| `main` | Versión estable producida |
| `develop` | Rama de integración actual |
| `feature/*` | Nuevas funcionalidades |
| `release/*` | Preparación de releases |
| `hotfix/*` | Parches de emergencia |

## 🏷️ Etiquetas (Tags)

```bash
# Crear tag de release
git tag v1.0.0

# Subir tags al remoto
git push origin main --follow-tags

# Ver todos los tags
git tag
```

## 🛡️ Recomendaciones

- Usa prefijos convencionales en commits: `feat:`, `fix:`, `docs:`, `refactor:`
- `main` y `develop` deben tener protecciones en GitHub
- Prefiere `rebase` sobre `merge` para historia lineal
- Nunca hardcodear credenciales en el código