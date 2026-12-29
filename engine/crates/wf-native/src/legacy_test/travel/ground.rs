//! A walker that follows live collision using the same directional input as the player.
//! A path across touching diagonal corners is not a path for a 16 x 8 footprint.
use super::{input, Layer, Session, World};
use std::collections::VecDeque;
use wf_core::content::GRID;

type Point = (i32, i32);
fn feet(w: &World) -> Point {
    let p = &w.pl_ref(w.player_idx(0).unwrap()).a;
    (p.x >> 8, p.y >> 8)
}

pub(in crate::legacy_test) fn path(w: &World, at: Point, goal: Point) -> Option<Vec<Point>> {
    let col = w.col.as_ref()?;
    let valid = |(x, y): Point| {
        x + 16 <= col.map.world_w
            && y + 8 <= col.map.world_h
            && col.test(Layer::Walk, x, y, x + 16, y + 8)
    };
    if !valid(at) || !valid(goal) {
        return None;
    }
    let index = |(x, y): Point| (y / 8) as usize * GRID + (x / 8) as usize;
    let mut back = vec![None; GRID * GRID];
    let start = (at.0 & !7, at.1 & !7);
    let end = (goal.0 & !7, goal.1 & !7);
    back[index(start)] = Some(start);
    let mut q = VecDeque::from([start]);
    while let Some(p @ (x, y)) = q.pop_front() {
        if p == end {
            let mut result = vec![goal];
            let mut next = end;
            while next != start {
                let prev = back[index(next)]?;
                let &(u, v) = result.last()?;
                if u != prev.0 && v != prev.1 {
                    result.push(next);
                }
                next = prev;
            }
            result.push(start);
            result.reverse();
            return Some(result);
        }
        for pt in [(x + 8, y), (x - 8, y), (x, y + 8), (x, y - 8)] {
            if valid(pt) && back[index(pt)].is_none() {
                back[index(pt)] = Some(p);
                q.push_back(pt);
            }
        }
    }
    None
}

pub(super) fn walk(s: &mut Session, point: Point, tolerance: i32) -> bool {
    let quiet = if s.world.data.sprite(1277).is_some() {
        input::L
    } else {
        0
    };
    navigate(s, point, tolerance, quiet)
}

pub(super) fn approach(s: &mut Session, point: Point, tolerance: i32) -> bool {
    navigate(s, point, tolerance, 0)
}

fn navigate(s: &mut Session, point: Point, tolerance: i32, modifier: u16) -> bool {
    let Some(plan) = path(&s.world, feet(&s.world), point) else {
        return false;
    };
    let room = s.world.field.as_ref().unwrap().area;
    for (i, &(x, y)) in plan.iter().enumerate() {
        let gap = if i + 1 == plan.len() { tolerance } else { 1 };
        let mut budget = 80 + feet(&s.world).0.abs_diff(x) * 3 + feet(&s.world).1.abs_diff(y) * 3;
        loop {
            let (u, v) = feet(&s.world);
            let dx = x - u;
            let dy = y - v;
            if dx.abs().max(dy.abs()) <= gap {
                break;
            }
            if budget == 0 || s.world.field.as_ref().unwrap().area != room {
                return false;
            }
            budget -= 1;
            let mut key = if dx.abs() > gap {
                if dx > 0 {
                    input::RIGHT
                } else {
                    input::LEFT
                }
            } else {
                0
            };
            if dy.abs() > gap {
                key |= if dy > 0 { input::DOWN } else { input::UP };
            }
            // Steer the last pixel towards a tight corner if the perpendicular axis sticks.
            if budget % 9 == 0 && dx != 0 && dy != 0 {
                key = if dx.abs() < dy.abs() {
                    if dx > 0 {
                        input::RIGHT
                    } else {
                        input::LEFT
                    }
                } else if dy > 0 {
                    input::DOWN
                } else {
                    input::UP
                };
            }
            s.step(&[key | modifier]);
        }
    }
    s.step(&[0]);
    let (x, y) = feet(&s.world);
    (x - point.0).abs().max((y - point.1).abs()) <= tolerance
}
