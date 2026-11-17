Tipurile de garanție — se fac o singură dată
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

*Contabilitate → Configurare → Tipuri de Garanție.*

Două câmpuri decid tot; restul sunt etichete:

* **Direcție** — *Primită (de la Client)* sau *Depusă (la Furnizor)*. De aici
  vine **semnul** tuturor cifrelor. O garanție primită e o datorie; una depusă e
  o creanță.
* **Cont Contabil Implicit** — contul pe care se acumulează sumele. De aici vine
  **ce intră în sold**: tot ce atinge contul ăsta, indiferent pe ce document.

În plus, **Cont Contabil Despăgubire** — contul pe care se adună penalitățile și
reparațiile; alimentează cifra *Total Penalități*.

Conturile uzuale în planul românesc: **4191** pentru garanții primite, **2678**
pentru cele depuse. Stabiliți-le împreună cu contabilul, nu din memorie.

Greșelile de setup nu dau eroare, dau **cifre tăcut greșite**:

* cont greșit → soldul rămâne **zero**, oricâte rețineri se fac;
* direcție greșită → soldurile ies cu **semn inversat**;
* garanție **fără tip** → toate cifrele ies zero, fără avertisment.

Produsul de retenție
~~~~~~~~~~~~~~~~~~~~

Modulul livrează un produs de serviciu folosit pe liniile de retenție din
facturi (``product_guarantee_smr``). Verificați că are **contul de venit /
cheltuială potrivit** pentru practica voastră înainte de prima reținere.

Secvența
~~~~~~~~

Numerele de garanție vin din secvența ``account.guarantee``, livrată cu modulul.
Numărul se atribuie **la creare**.

Verificarea periodică
~~~~~~~~~~~~~~~~~~~~~

Două lucruri care nu sunt semnalate de sistem și merită trecute în procedura
internă:

* **lunar** — comparați soldul garanțiilor cu balanța contabilă a contului de
  garanții, și căutați garanțiile **fără tip**;
* **trimestrial** — listați garanțiile cu **dată de expirare depășită** și sold
  nenul. Sunt bani de restituit, iar modulul nu alertează singur.

Ce instalați în plus
~~~~~~~~~~~~~~~~~~~~

Pentru reținerea automată din decontul de lucrări, instalați
``project_settlement_guarantee``. Fără el, reținerile se introduc din
contabilitate.
