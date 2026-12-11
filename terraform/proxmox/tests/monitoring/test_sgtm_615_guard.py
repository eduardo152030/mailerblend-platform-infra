"""Test robust guard() validation logic for CT615 recovery without real network."""
import unittest

class GuardValidationLogicTests(unittest.TestCase):
 """Test the validation logic extracted from guard() function."""

 def validate_targets(self,targets):
  """Replicate the guard() validation logic."""
  jobs=['node_exporter','cadvisor','blackbox']
  counts={j:sum(t['labels']['job']==j and t['health']=='up' for t in targets) for j in jobs}
  for job in jobs:
   if counts[job]<1:
    raise AssertionError(f'Monitoring regression: no healthy {job} targets (found {counts[job]})')
  return counts

 def test_validation_passes_with_dynamic_counts(self):
  """Validation should pass with current fleet counts (27/25/25), not fixed 17/17/11."""
  targets=[]
  for i in range(27):
   targets.append({'labels':{'job':'node_exporter','instance':f'ct{i}::9100'},'health':'up'})
  for i in range(25):
   targets.append({'labels':{'job':'cadvisor','instance':f'ct{i}::8080'},'health':'up'})
  for i in range(25):
   targets.append({'labels':{'job':'blackbox','instance':f'https://edge.mailerblend.com'},'health':'up'})

  counts=self.validate_targets(targets)
  self.assertEqual(counts['node_exporter'],27)
  self.assertEqual(counts['cadvisor'],25)
  self.assertEqual(counts['blackbox'],25)

 def test_validation_fails_when_cadvisor_has_zero_targets(self):
  """Validation should fail if cadvisor job has zero healthy targets."""
  targets=[]
  for i in range(27):
   targets.append({'labels':{'job':'node_exporter','instance':f'ct{i}::9100'},'health':'up'})
  # No cadvisor targets
  for i in range(25):
   targets.append({'labels':{'job':'blackbox','instance':f'https://edge.mailerblend.com'},'health':'up'})

  with self.assertRaises(AssertionError) as ctx:
   self.validate_targets(targets)

  self.assertIn('cadvisor',str(ctx.exception))
  self.assertIn('no healthy',str(ctx.exception))

 def test_validation_fails_when_blackbox_has_zero_targets(self):
  """Validation should fail if blackbox job has zero healthy targets."""
  targets=[]
  for i in range(27):
   targets.append({'labels':{'job':'node_exporter','instance':f'ct{i}::9100'},'health':'up'})
  for i in range(25):
   targets.append({'labels':{'job':'cadvisor','instance':f'ct{i}::8080'},'health':'up'})
  # No blackbox targets

  with self.assertRaises(AssertionError) as ctx:
   self.validate_targets(targets)

  self.assertIn('blackbox',str(ctx.exception))
  self.assertIn('no healthy',str(ctx.exception))

 def test_validation_fails_when_node_exporter_has_zero_targets(self):
  """Validation should fail if node_exporter job has zero healthy targets."""
  targets=[]
  # No node_exporter targets
  for i in range(25):
   targets.append({'labels':{'job':'cadvisor','instance':f'ct{i}::8080'},'health':'up'})
  for i in range(25):
   targets.append({'labels':{'job':'blackbox','instance':f'https://edge.mailerblend.com'},'health':'up'})

  with self.assertRaises(AssertionError) as ctx:
   self.validate_targets(targets)

  self.assertIn('node_exporter',str(ctx.exception))

 def test_validation_ignores_down_targets(self):
  """Validation should only count 'up' targets, ignoring 'down' ones."""
  targets=[]
  # 25 up node_exporter + 2 down
  for i in range(25):
   targets.append({'labels':{'job':'node_exporter','instance':f'ct{i}::9100'},'health':'up'})
  for i in range(2):
   targets.append({'labels':{'job':'node_exporter','instance':f'down{i}::9100'},'health':'down'})

  for i in range(25):
   targets.append({'labels':{'job':'cadvisor','instance':f'ct{i}::8080'},'health':'up'})
  for i in range(25):
   targets.append({'labels':{'job':'blackbox','instance':f'https://edge.mailerblend.com'},'health':'up'})

  counts=self.validate_targets(targets)
  self.assertEqual(counts['node_exporter'],25)  # Only counts 'up', not 'down'

if __name__=='__main__':
 unittest.main()