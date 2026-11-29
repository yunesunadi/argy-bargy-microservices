async function vote(url, method = 'POST') {
  try {
    const response = await fetch(url, {
      method: method,
      headers: {
        'Content-Type': 'application/json'
      }
    });

    if (!response.ok) {
      throw new Error('Vote failed');
    }

    return await response.json();
  } catch (error) {
    console.error('Error voting:', error);
    return null;
  }
}

function updateVoteUI(container, data) {
  if (!data) return;

  const scoreEl = container.querySelector('.vote-score');
  const upvoteBtn = container.querySelector('.vote-upvote');
  const downvoteBtn = container.querySelector('.vote-downvote');

  if (scoreEl) {
    scoreEl.textContent = data.score;
  }

  if (upvoteBtn) {
    if (data.user_upvote_id) {
      upvoteBtn.classList.add('voted');
      upvoteBtn.dataset.voteId = data.user_upvote_id;
    } else {
      upvoteBtn.classList.remove('voted');
      upvoteBtn.dataset.voteId = '';
    }
  }

  if (downvoteBtn) {
    if (data.user_downvote_id) {
      downvoteBtn.classList.add('voted');
      downvoteBtn.dataset.voteId = data.user_downvote_id;
    } else {
      downvoteBtn.classList.remove('voted');
      downvoteBtn.dataset.voteId = '';
    }
  }
}

function initVoting(container) {
  const upvoteBtn = container.querySelector('.vote-upvote');
  const downvoteBtn = container.querySelector('.vote-downvote');
  const itemType = container.dataset.itemType; // 'question' or 'answer'
  const itemId = container.dataset.itemId;

  if (upvoteBtn) {
    upvoteBtn.addEventListener('click', async (e) => {
      e.preventDefault();

      let url;
      const voteId = upvoteBtn.dataset.voteId;

      if (voteId) {
        // Already upvoted, undo it
        url = itemType === 'question'
          ? `/questions/detail/${itemId}/upvotes/delete/${voteId}`
          : `/answers/detail/${itemId}/upvotes/delete/${voteId}`;
      } else if (downvoteBtn.dataset.voteId) {
        // Already downvoted, can't upvote
        alert('Only 1 up or down vote is accepted.');
        return;
      } else {
        // Not voted yet, upvote
        url = itemType === 'question'
          ? `/questions/detail/${itemId}/upvotes/add`
          : `/answers/detail/${itemId}/upvotes/add`;
      }

      const data = await vote(url);
      updateVoteUI(container, data);
    });
  }

  if (downvoteBtn) {
    downvoteBtn.addEventListener('click', async (e) => {
      e.preventDefault();

      let url;
      const voteId = downvoteBtn.dataset.voteId;

      if (voteId) {
        // Already downvoted, undo it
        url = itemType === 'question'
          ? `/questions/detail/${itemId}/downvotes/delete/${voteId}`
          : `/answers/detail/${itemId}/downvotes/delete/${voteId}`;
      } else if (upvoteBtn.dataset.voteId) {
        // Already upvoted, can't downvote
        alert('Only 1 up or down vote is accepted.');
        return;
      } else {
        // Not voted yet, downvote
        url = itemType === 'question'
          ? `/questions/detail/${itemId}/downvotes/add`
          : `/answers/detail/${itemId}/downvotes/add`;
      }

      const data = await vote(url);
      updateVoteUI(container, data);
    });
  }
}

document.addEventListener('DOMContentLoaded', function () {
  const containers = document.querySelectorAll('.voting-container');
  containers.forEach(initVoting);

  initRightAnswers();
  initBookmarks();
});

function initRightAnswers() {
  const rightAnswerBtns = document.querySelectorAll('.right-answer-btn');

  rightAnswerBtns.forEach(btn => {
    btn.addEventListener('click', async (e) => {
      e.preventDefault();

      const container = btn.closest('.right-answer-container');
      const answerId = container.dataset.answerId;
      const rightAnswerId = btn.dataset.rightAnswerId;

      let url;

      if (rightAnswerId) {
        // Already marked as right answer, undo it
        const yes = confirm('Are you sure you want to remove this right answer?');
        if (!yes) return;
        url = `/answers/detail/${answerId}/right-answers/delete/${rightAnswerId}`;
      } else {
        // Mark as right answer
        const yes = confirm('Are you sure you want to mark this answer as the best answer?');
        if (!yes) return;
        url = `/answers/detail/${answerId}/right-answers/add`;
      }

      const data = await vote(url);

      if (!data) {
        alert('Could not update the accepted answer. Please try again.');
        return;
      }

      if (data.is_accepted) {
        // Only one answer can be accepted.
        rightAnswerBtns.forEach(other => {
          if (other !== btn) {
            updateRightAnswerUI(other, { is_accepted: false });
          }
        });
      }

      updateRightAnswerUI(btn, data);
    });
  });
}

function updateRightAnswerUI(btn, data) {
  if (data.is_accepted) {
    btn.classList.add('accepted');
    btn.dataset.rightAnswerId = data.right_answer_id;
    btn.title = 'You have accepted this as the best answer (click to undo)';
  } else {
    btn.classList.remove('accepted');
    btn.dataset.rightAnswerId = '';
    btn.title = 'Accept this as the best answer';
  }
}

function initBookmarks() {
  const bookmarkContainers = document.querySelectorAll('.bookmark-container');

  bookmarkContainers.forEach(container => {
    const btn = container.querySelector('.bookmark-btn');
    if (!btn) return;

    btn.addEventListener('click', async (e) => {
      e.preventDefault();

      const questionId = container.dataset.questionId;
      const bookmarkId = btn.dataset.bookmarkId;

      let url;

      if (bookmarkId) {
        // Already bookmarked, remove it
        url = `/questions/detail/${questionId}/bookmarks/delete/${bookmarkId}`;
      } else {
        // Not bookmarked yet, add it
        url = `/questions/detail/${questionId}/bookmarks/add`;
      }

      const data = await vote(url);
      if (data) {
        updateBookmarkUI(container, data);
      }
    });
  });
}

function updateBookmarkUI(container, data) {
  const btn = container.querySelector('.bookmark-btn');
  const countEl = container.querySelector('.bookmark-count');
  const filledIcon = container.querySelector('.bookmark-icon-filled');
  const outlineIcon = container.querySelector('.bookmark-icon-outline');

  if (data.is_bookmarked) {
    btn.classList.add('bookmarked');
    btn.dataset.bookmarkId = data.bookmark_id;
    btn.title = 'You have bookmarked this question (click to undo)';
    filledIcon.classList.remove('d-none');
    outlineIcon.classList.add('d-none');
  } else {
    btn.classList.remove('bookmarked');
    btn.dataset.bookmarkId = '';
    btn.title = 'Bookmark this question';
    filledIcon.classList.add('d-none');
    outlineIcon.classList.remove('d-none');
  }

  if (countEl) {
    countEl.textContent = data.bookmark_count > 0 ? data.bookmark_count : '';
  }
}
