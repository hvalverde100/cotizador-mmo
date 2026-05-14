document.addEventListener("DOMContentLoaded", () => {
  const search = document.getElementById("productSearch");
  const select = document.getElementById("productSelect");

  if (search && select) {
    const allOptions = Array.from(select.options).map(o => ({
      value: o.value,
      text: o.text,
      name: o.dataset.name || o.text.toLowerCase()
    }));

    search.addEventListener("input", () => {
      const q = search.value.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
      select.innerHTML = "";

      const filtered = allOptions.filter(o => {
        const name = o.name.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
        return name.includes(q);
      });

      const results = filtered.length ? filtered : allOptions;

      results.forEach(o => {
        const opt = document.createElement("option");
        opt.value = o.value;
        opt.text = o.text;
        opt.dataset.name = o.name;
        select.appendChild(opt);
      });
    });
  }

  const tableSearch = document.getElementById("tableSearch");
  const dataTable = document.getElementById("dataTable");

  if (tableSearch && dataTable) {
    tableSearch.addEventListener("input", () => {
      const q = tableSearch.value.toLowerCase();
      Array.from(dataTable.rows).forEach((row, idx) => {
        if (idx === 0) return;
        row.style.display = row.innerText.toLowerCase().includes(q) ? "" : "none";
      });
    });
  }
});