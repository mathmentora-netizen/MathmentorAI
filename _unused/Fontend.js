 function updateTodo(){
    var boxes = document.querySelectorAll('.todo-row input[type="checkbox"]');
    var done = 0;
    boxes.forEach(function(b){ if(b.checked) done++; });
    document.getElementById('todoCount').textContent = done + '/' + boxes.length + ' เสร็จแล้ว';
  }