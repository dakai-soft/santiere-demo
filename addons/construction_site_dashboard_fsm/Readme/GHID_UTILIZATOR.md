# Ghid utilizator — Intervenții după recepție

## 1. Descriere
Arată ce s-a lucrat la clădirile predate: câte intervenții, câte ore, cât au costat cele în garanție
(cost al firmei) și cât s-a facturat pentru celelalte. Datele vin din task-urile Field Service ale
șantierelor, create după recepție.

## 2. Configurare

| Element | Ce face |
|---------|---------|
| Filtrul **Perioadă** | Implicit anul curent; după data intervenției. |
| Filtrele **Șantier, Manager proiect, Client** | Restrâng la șantierele alese. |
| Filtrul **Facturare** | *În garanție* (bifa *Under Warranty*) sau *Facturabilă*. |
| Filtrul **Stare șantier** | În execuție / în garanție / închis. |

## 3. Pași de utilizare
1. *Dashboards → Șantiere — Garanție și mentenanță → Intervenții după recepție*.
2. Cardurile: **Intervenții** (și ore), **Cost în garanție** (și ce parte din costul intervențiilor
   reprezintă), **Facturat** (și marja pe intervențiile facturabile).
3. **Intervenții pe lună** și **Cost pe șantier**, împărțite pe *În garanție / Facturabilă*.
4. **Ultimele intervenții**: data, intervenția, șantierul, facturarea, ore, cost, facturat.
5. Click pe un grafic deschide raportul cu lista intervențiilor.

## 4. Depanare

| Ce vedeți | De ce | Ce faceți |
|-----------|-------|-----------|
| O intervenție lipsește | Șantierul nu e Field Service, nu are recepție, sau task-ul a fost creat înainte de recepție. | Închideți șantierul cu garanție; creați intervenția după recepție. |
| Cost 0 | Nu există pontaje pe task. | Pontați orele pe intervenție. |
| Intervenție în garanție apare facturabilă | Bifa *Under Warranty* lipsește. | Bifați-o pe task. |
