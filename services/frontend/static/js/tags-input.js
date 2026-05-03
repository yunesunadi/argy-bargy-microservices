const MAX_TAGS = 4;
const NO_RESULTS_MSG = "No results found";

const container = document.querySelector(".tags-input-container");
const optionsList = container.querySelector(".tags-input-options");
const tagsList = container.querySelector(".tags-input-list");
const hiddenInput = container.querySelector(".tags-input-hidden");

const availableTags = JSON.parse(container.dataset.tags || "[]");

const initialTagIds = JSON.parse(container.dataset.selected || "[]");

init();

function init() {
  if (initialTagIds.length > 0) {
    setSelectedTagIds(initialTagIds);
  }
  renderSelectedTags();
  renderOptions();
  setupInputListeners();
}

function getSelectedTagIds() {
  return JSON.parse(hiddenInput.value) || [];
}

function setSelectedTagIds(ids) {
  hiddenInput.value = JSON.stringify(ids);
}

function getTagById(id) {
  return availableTags.find(t => t.id === id);
}

function getTagByName(name) {
  const normalized = name.trim().toLowerCase();
  return availableTags.find(t => t.name.toLowerCase() === normalized);
}

function addTagById(tagId) {
  const selectedIds = getSelectedTagIds();

  if (selectedIds.includes(tagId)) return false;

  if (selectedIds.length >= MAX_TAGS) {
    alert(`Maximum ${MAX_TAGS} tags allowed.`);
    return false;
  }

  selectedIds.push(tagId);
  setSelectedTagIds(selectedIds);
  renderSelectedTags();
  renderOptions();
  return true;
}

function removeTagById(tagId) {
  const selectedIds = getSelectedTagIds();
  const index = selectedIds.indexOf(tagId);

  if (index > -1) {
    selectedIds.splice(index, 1);
    setSelectedTagIds(selectedIds);
    renderSelectedTags();
    renderOptions();
  }
}

function renderSelectedTags() {
  const selectedIds = getSelectedTagIds();

  const chipsHTML = selectedIds.map(id => {
    const tag = getTagById(id);
    if (!tag) return "";
    return `<li class="tag">${tag.name}<i class="fa-solid fa-xmark remove-tag" data-id="${tag.id}"></i></li>`;
  }).join("");

  tagsList.innerHTML = `${chipsHTML}<input type="text" class="tags-input-field" placeholder="e.g. (python flask)" />`;

  tagsList.querySelectorAll(".remove-tag").forEach(btn => {
    btn.addEventListener("click", (e) => {
      e.stopPropagation();
      removeTagById(parseInt(e.target.dataset.id));
    });
  });

  setupInputListeners();
}

function renderOptions(filter = "") {
  const selectedIds = getSelectedTagIds();
  const filterLower = filter.toLowerCase();

  const filtered = availableTags.filter(tag =>
    tag.name.toLowerCase().includes(filterLower)
  );

  if (filtered.length === 0) {
    optionsList.innerHTML = `<li class="tag-option no-result">${NO_RESULTS_MSG}</li>`;
    return;
  }

  const optionsHTML = filtered.map(tag => {
    const isDisabled = selectedIds.includes(tag.id);
    const highlighted = filter
      ? tag.name.replace(new RegExp(`(${filter})`, "gi"), "<span class='highlight'>$1</span>")
      : tag.name;
    return `<li class="tag-option ${isDisabled ? "disable" : ""}" data-id="${tag.id}">${highlighted}</li>`;
  }).join("");

  optionsList.innerHTML = optionsHTML;

  optionsList.querySelectorAll(".tag-option:not(.disable):not(.no-result)").forEach(option => {
    option.addEventListener("click", () => {
      addTagById(parseInt(option.dataset.id));
      clearInput();
    });
  });
}

function showOptions() {
  optionsList.classList.add("show");
}

function hideOptions() {
  optionsList.classList.remove("show");
}

function setupInputListeners() {
  const input = tagsList.querySelector(".tags-input-field");
  if (!input) return;

  input.addEventListener("input", (e) => {
    showOptions();
    renderOptions(e.target.value.trim());
  });

  input.addEventListener("keydown", (e) => {
    if (["Enter", ","].includes(e.key)) {
      e.preventDefault();
      let value = input.value.trim();
      if (value.endsWith(",")) value = value.slice(0, -1);

      if (value) {
        const tag = getTagByName(value);
        if (tag && addTagById(tag.id)) {
          clearInput();
        }
      }
    }
  });
}

document.addEventListener("click", (e) => {
  if (!container.contains(e.target)) {
    hideOptions();
  }
});

function clearInput() {
  const input = tagsList.querySelector(".tags-input-field");
  if (input) {
    input.value = "";
    input.focus();
  }
  renderOptions();
}
