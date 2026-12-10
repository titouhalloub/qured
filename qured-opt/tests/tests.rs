use qured_opt::rng::Rng;
use qured_opt::*;

fn naive_energy(q: &[Vec<f64>], x: &[u8]) -> f64 {
    let n = q.len();
    let mut e = 0.0;
    for i in 0..n {
        for j in 0..n {
            e += q[i][j] * (x[i] as f64) * (x[j] as f64);
        }
    }
    e
}

fn random_dense(n: usize, seed: u64) -> Vec<Vec<f64>> {
    let mut rng = Rng::new(seed);
    (0..n)
        .map(|_| (0..n).map(|_| (rng.next_f64() * 2.0 - 1.0) * 10.0).collect())
        .collect()
}

fn all_states(n: usize) -> impl Iterator<Item = Vec<u8>> {
    (0u64..(1u64 << n)).map(move |m| (0..n).map(|i| ((m >> i) & 1) as u8).collect())
}

#[test]
fn energy_matches_naive_x_t_q_x_for_all_states() {
    for seed in 0..5 {
        let q = random_dense(8, seed);
        let m = Qubo::from_dense(&q).unwrap();
        for x in all_states(8) {
            let a = m.energy(&x);
            let b = naive_energy(&q, &x);
            assert!((a - b).abs() < 1e-9, "seed {seed}: {a} vs {b}");
        }
    }
}

#[test]
fn duplicate_and_mirrored_triplets_are_summed() {
    // x0*x1 appears as (0,1,1), (1,0,2), (0,1,0.5) -> coupling 3.5 ; diagonal (2,2) twice -> 5
    let t = vec![(0, 1, 1.0), (1, 0, 2.0), (0, 1, 0.5), (2, 2, 2.0), (2, 2, 3.0)];
    let m = Qubo::from_triplets(3, &t).unwrap();
    assert_eq!(m.num_couplings(), 1);
    assert!((m.energy(&[1, 1, 0]) - 3.5).abs() < 1e-12);
    assert!((m.energy(&[0, 0, 1]) - 5.0).abs() < 1e-12);
    assert!((m.energy(&[1, 1, 1]) - 8.5).abs() < 1e-12);
}

#[test]
fn offset_is_included() {
    let mut m = Qubo::from_triplets(2, &[(0, 0, 1.0)]).unwrap();
    m.set_offset(7.0);
    assert!((m.energy(&[0, 0]) - 7.0).abs() < 1e-12);
    assert!((m.energy(&[1, 0]) - 8.0).abs() < 1e-12);
    assert!((solve_exact(&m).unwrap().energy - 7.0).abs() < 1e-12);
}

#[test]
fn invalid_input_is_rejected() {
    assert!(Qubo::from_triplets(0, &[]).is_err());
    assert!(Qubo::from_triplets(3, &[(0, 3, 1.0)]).is_err());
    assert!(Qubo::from_triplets(3, &[(0, 1, f64::NAN)]).is_err());
    assert!(Qubo::from_triplets(3, &[(0, 1, f64::INFINITY)]).is_err());
    assert!(Qubo::from_dense(&[vec![1.0, 2.0]]).is_err());
    let m = Qubo::from_triplets(2, &[(0, 0, 1.0)]).unwrap();
    assert!(solve_sa(&m, &SaParams { sweeps: 0, ..Default::default() }).is_err());
    assert!(solve_tabu(&m, &TabuParams { restarts: 0, ..Default::default() }).is_err());
    let big = Qubo::from_triplets(31, &[(0, 0, 1.0)]).unwrap();
    assert!(solve_exact(&big).is_err());
}

#[test]
fn exact_solver_matches_enumeration() {
    for seed in 0..10 {
        let n = 10;
        let q = random_dense(n, 100 + seed);
        let m = Qubo::from_dense(&q).unwrap();
        let brute = all_states(n).map(|x| naive_energy(&q, &x)).fold(f64::INFINITY, f64::min);
        let s = solve_exact(&m).unwrap();
        assert_eq!(s.certificate, Certificate::Exact);
        assert!((s.energy - brute).abs() < 1e-9, "seed {seed}: {} vs {}", s.energy, brute);
    }
}

#[test]
fn diagonal_only_problem_is_solved_exactly() {
    let diag = [3.0, -2.0, 0.5, -0.1, 4.0, -7.0];
    let t: Vec<_> = diag.iter().enumerate().map(|(i, &v)| (i, i, v)).collect();
    let m = Qubo::from_triplets(6, &t).unwrap();
    let want: Vec<u8> = diag.iter().map(|&v| if v < 0.0 { 1 } else { 0 }).collect();
    assert_eq!(solve_sa(&m, &SaParams::default()).unwrap().x, want);
    assert_eq!(solve_tabu(&m, &TabuParams::default()).unwrap().x, want);
}

#[test]
fn sa_and_tabu_reach_exact_optimum_on_random_instances() {
    for seed in 0..20 {
        let n = 18;
        let q = random_dense(n, 1000 + seed);
        let m = Qubo::from_dense(&q).unwrap();
        let opt = solve_exact(&m).unwrap().energy;
        let sa = solve_sa(&m, &SaParams { sweeps: 500, restarts: 16, seed, ..Default::default() }).unwrap();
        let tb = solve_tabu(&m, &TabuParams { iterations: 3000, restarts: 16, seed, ..Default::default() }).unwrap();
        assert!((sa.energy - opt).abs() < 1e-9, "SA seed {seed}: {} vs optimum {}", sa.energy, opt);
        assert!((tb.energy - opt).abs() < 1e-9, "tabu seed {seed}: {} vs optimum {}", tb.energy, opt);
        assert_eq!(sa.certificate, Certificate::Heuristic);
    }
}

fn complete_graph(n: usize) -> Vec<(usize, usize, f64)> {
    let mut e = Vec::new();
    for i in 0..n {
        for j in (i + 1)..n {
            e.push((i, j, 1.0));
        }
    }
    e
}

#[test]
fn maxcut_known_optima() {
    // K_10: max cut = floor(10^2/4) = 25 ; K_11: 30
    for (n, cut) in [(10usize, 25.0), (11, 30.0)] {
        let m = Qubo::max_cut(n, &complete_graph(n)).unwrap();
        let s = solve_sa(&m, &SaParams::default()).unwrap();
        assert!((s.energy + cut).abs() < 1e-9, "K_{n}: got {}", -s.energy);
        let e = solve_exact(&m).unwrap();
        assert!((e.energy + cut).abs() < 1e-9);
    }
    // Even cycle C_20 is bipartite: max cut = 20
    let cyc: Vec<_> = (0..20).map(|i| (i, (i + 1) % 20, 1.0)).collect();
    let m = Qubo::max_cut(20, &cyc).unwrap();
    assert!((solve_sa(&m, &SaParams::default()).unwrap().energy + 20.0).abs() < 1e-9);
    assert!((solve_tabu(&m, &TabuParams::default()).unwrap().energy + 20.0).abs() < 1e-9);
    // Petersen graph: max cut = 12
    let mut pet = Vec::new();
    for i in 0..5 {
        pet.push((i, (i + 1) % 5, 1.0));
        pet.push((i, i + 5, 1.0));
        pet.push((5 + i, 5 + (i + 2) % 5, 1.0));
    }
    let m = Qubo::max_cut(10, &pet).unwrap();
    assert!((solve_exact(&m).unwrap().energy + 12.0).abs() < 1e-9);
    assert!((solve_sa(&m, &SaParams::default()).unwrap().energy + 12.0).abs() < 1e-9);
}

#[test]
fn results_do_not_depend_on_thread_count() {
    let q = random_dense(40, 7);
    let m = Qubo::from_dense(&q).unwrap();
    let a = solve_sa(&m, &SaParams { threads: 1, seed: 5, restarts: 12, ..Default::default() }).unwrap();
    let b = solve_sa(&m, &SaParams { threads: 4, seed: 5, restarts: 12, ..Default::default() }).unwrap();
    assert_eq!(a.x, b.x);
    assert_eq!(a.restart_energies, b.restart_energies);
    let c = solve_tabu(&m, &TabuParams { threads: 1, seed: 5, restarts: 12, ..Default::default() }).unwrap();
    let d = solve_tabu(&m, &TabuParams { threads: 3, seed: 5, restarts: 12, ..Default::default() }).unwrap();
    assert_eq!(c.x, d.x);
}

#[test]
fn different_seeds_give_different_restart_streams() {
    let q = random_dense(60, 11);
    let m = Qubo::from_dense(&q).unwrap();
    let a = solve_sa(&m, &SaParams { sweeps: 5, seed: 1, restarts: 4, ..Default::default() }).unwrap();
    let b = solve_sa(&m, &SaParams { sweeps: 5, seed: 2, restarts: 4, ..Default::default() }).unwrap();
    assert_ne!(a.restart_energies, b.restart_energies);
}

#[test]
fn reported_energy_equals_recomputed_energy() {
    let q = random_dense(50, 21);
    let m = Qubo::from_dense(&q).unwrap();
    for s in [
        solve_sa(&m, &SaParams::default()).unwrap(),
        solve_tabu(&m, &TabuParams::default()).unwrap(),
    ] {
        assert!((s.energy - m.energy(&s.x)).abs() < 1e-12);
        assert!(s.restarts_hitting_best >= 1 && s.restarts_hitting_best <= s.restarts);
    }
}

#[test]
fn legacy_parameters_work() {
    let q = random_dense(20, 3);
    let m = Qubo::from_dense(&q).unwrap();
    let opt = solve_exact(&m).unwrap().energy;
    let s = solve_sa(&m, &SaParams::from_legacy(2000, 100.0, 0.995, 9)).unwrap();
    assert!((s.energy - opt).abs() < 1e-9);
}

#[test]
fn single_variable_and_empty_coupling_models() {
    let m = Qubo::from_triplets(1, &[(0, 0, -1.0)]).unwrap();
    assert_eq!(solve_sa(&m, &SaParams::default()).unwrap().x, vec![1]);
    assert_eq!(solve_tabu(&m, &TabuParams::default()).unwrap().x, vec![1]);
    let z = Qubo::from_triplets(4, &[]).unwrap();
    assert_eq!(solve_sa(&z, &SaParams::default()).unwrap().energy, 0.0);
}
